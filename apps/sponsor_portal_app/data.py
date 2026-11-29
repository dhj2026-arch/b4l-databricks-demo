"""Data access for the Sponsor Portal: two identities, or a deterministic mock.

- The app's service principal reads the media kit (gold.sponsor_metrics) and nothing else.
- Sponsor reporting is read with the signed-in user's token, so the Unity Catalog row filter decides what they see.
No Streamlit import here; caching lives in app.py.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd

import mock_data
import sponsor_rules as sr

_IDENT = re.compile(r"^[A-Za-z0-9_\-]+$")


def _env_flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    catalog: str = field(default_factory=lambda: os.getenv("B4L_CATALOG", "serverless_stable_yqq46w_catalog"))
    schema_prefix: str = field(default_factory=lambda: os.getenv("B4L_SCHEMA_PREFIX", "b4l"))
    warehouse_id: str = field(default_factory=lambda: os.getenv("DATABRICKS_WAREHOUSE_ID", ""))
    use_mock: bool = field(default_factory=lambda: _env_flag("B4L_USE_MOCK"))

    @property
    def gold(self) -> str:
        for part in (self.catalog, f"{self.schema_prefix}_gold"):
            if not _IDENT.match(part):
                raise ValueError(f"Invalid identifier: {part!r}")
        return f"`{self.catalog}`.`{self.schema_prefix}_gold`"


def _convert(series: pd.Series, type_name: str) -> pd.Series:
    t = type_name.upper()
    if t in ("INT", "LONG", "SHORT", "BYTE", "BIGINT", "SMALLINT", "TINYINT"):
        return pd.to_numeric(series, errors="coerce").astype("Int64")
    if t in ("DOUBLE", "FLOAT", "DECIMAL"):
        return pd.to_numeric(series, errors="coerce").astype(float)
    if t == "BOOLEAN":
        return series.map({"true": True, "false": False, True: True, False: False})
    if t == "DATE":
        return pd.to_datetime(series, errors="coerce").dt.date
    if t in ("TIMESTAMP", "TIMESTAMP_NTZ"):
        return pd.to_datetime(series, errors="coerce")
    if t == "ARRAY":
        return series.map(lambda v: json.loads(v) if isinstance(v, str) else v)
    return series


def query(w: Any, warehouse_id: str, statement: str) -> pd.DataFrame:
    from databricks.sdk.service import sql

    resp = w.statement_execution.execute_statement(statement=statement, warehouse_id=warehouse_id, wait_timeout="30s",
                                                   disposition=sql.Disposition.INLINE, format=sql.Format.JSON_ARRAY)
    deadline = time.time() + 120
    while resp.status.state in (sql.StatementState.PENDING, sql.StatementState.RUNNING):
        if time.time() > deadline:
            w.statement_execution.cancel_execution(resp.statement_id)
            raise TimeoutError("SQL statement timed out")
        time.sleep(1)
        resp = w.statement_execution.get_statement(resp.statement_id)
    if resp.status.state != sql.StatementState.SUCCEEDED:
        raise PermissionError(resp.status.error.message if resp.status.error else str(resp.status.state))
    columns = resp.manifest.schema.columns if resp.manifest and resp.manifest.schema else []
    rows = list(resp.result.data_array or []) if resp.result else []
    for i in range(1, getattr(resp.manifest, "total_chunk_count", None) or 1):
        rows.extend(w.statement_execution.get_statement_result_chunk_n(resp.statement_id, i).data_array or [])
    df = pd.DataFrame(rows, columns=[c.name for c in columns])
    for c in columns:
        df[c.name] = _convert(df[c.name], c.type_name.value if hasattr(c.type_name, "value") else str(c.type_name))
    return df


ACCESS_PROBES = (
    ("media kit", "sponsor_metrics", True),
    ("sponsor reporting", "sponsor_contracts", False),
    ("player features", "player_features", False),
)


class MockPortal:
    name = "mock"

    def __init__(self, as_of: date | None = None, user: str = "demo.sponsor@example.com"):
        self.as_of = as_of or date(2026, 11, 23)
        self._user = user

    def metrics(self) -> pd.DataFrame:
        return mock_data.sponsor_metrics(self.as_of)

    def whoami(self) -> str:
        return self._user

    def my_contracts(self) -> pd.DataFrame:
        return mock_data.contracts(self.as_of)

    def my_delivery(self) -> pd.DataFrame:
        return mock_data.delivery(self.as_of)

    def my_engagement(self) -> pd.DataFrame:
        return mock_data.engagement(self.as_of)

    def app_identity(self) -> str:
        return "mock service principal"

    def app_access(self) -> list[tuple[str, str, bool, str]]:
        return [(label, table, ok, "mock") for label, table, ok in ACCESS_PROBES]


class LivePortal:
    name = "live"

    def __init__(self, settings: Settings, app_client: Any, user_client: Any | None):
        self.s, self.app, self.user = settings, app_client, user_client
        self.as_of: date | None = None

    def _app(self, statement: str) -> pd.DataFrame:
        return query(self.app, self.s.warehouse_id, statement)

    def _user(self, statement: str) -> pd.DataFrame:
        if self.user is None:
            raise PermissionError("No signed-in user token (open the app from Databricks Apps)")
        return query(self.user, self.s.warehouse_id, statement)

    def metrics(self) -> pd.DataFrame:
        df = self._app(f"SELECT * FROM {self.s.gold}.sponsor_metrics ORDER BY month, metric_group, metric_key")
        self.as_of = max(df["month"]) if not df.empty else None
        return df[sr.METRICS_COLUMNS]

    def whoami(self) -> str:
        return str(self._user("SELECT current_user() AS u")["u"].iloc[0])

    def my_contracts(self) -> pd.DataFrame:
        return self._user(f"SELECT * FROM {self.s.gold}.sponsor_contracts ORDER BY contract_id")[
            sr.GOLD_CONTRACT_COLUMNS]

    def my_delivery(self) -> pd.DataFrame:
        return self._user(f"SELECT * FROM {self.s.gold}.sponsor_delivery_monthly ORDER BY contract_id, month")[
            sr.DELIVERY_COLUMNS]

    def my_engagement(self) -> pd.DataFrame:
        return self._user(
            f"SELECT * FROM {self.s.gold}.sponsor_engagement_monthly ORDER BY contract_id, month, activation_type")[
            sr.ENGAGEMENT_COLUMNS]

    def app_identity(self) -> str:
        return str(self._app("SELECT current_user() AS u")["u"].iloc[0])

    def app_access(self) -> list[tuple[str, str, bool, str]]:
        """Try each table as the app's service principal: only the media kit should be readable."""
        out = []
        for label, table, _ in ACCESS_PROBES:
            try:
                n = self._app(f"SELECT count(*) AS n FROM {self.s.gold}.{table}")["n"].iloc[0]
                out.append((label, table, True, f"{int(n):,} rows readable"))
            except Exception as e:  # noqa: BLE001
                out.append((label, table, False, str(e).split("\n")[0][:160]))
        return out


def portal(settings: Settings, user_token: str | None = None):
    if settings.use_mock:
        return MockPortal()
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.core import Config

    app_client = WorkspaceClient()
    user_client = None
    if user_token:
        user_client = WorkspaceClient(config=Config(host=app_client.config.host, token=user_token, auth_type="pat"))
    elif os.getenv("DATABRICKS_CONFIG_PROFILE"):
        user_client = app_client  # local run: the developer's own identity
    return LivePortal(settings, app_client, user_client)
