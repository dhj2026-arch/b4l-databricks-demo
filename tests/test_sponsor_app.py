"""The apps ship without src/b4l: their sponsor_rules copy, quote maths and mock frames must match the contracts."""

import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from b4l import generator, schemas
from b4l import pricing_rules as pr
from b4l import sponsorship as sp

ROOT = Path(__file__).resolve().parents[1]
SPONSOR_DIR, STAFF_DIR = ROOT / "apps" / "sponsor_portal_app", ROOT / "apps" / "staff_ops_app"
AS_OF = date(2026, 11, 23)
APP_MODULES = ("data", "mock_data", "sponsor_rules")


def _load(app_dir: Path):
    """Import an app's modules without clashing with the other app's modules of the same name."""
    saved = {k: sys.modules.pop(k) for k in APP_MODULES if k in sys.modules}
    sys.path.insert(0, str(app_dir))
    try:
        import data
        import mock_data
        import sponsor_rules
    finally:
        sys.path.remove(str(app_dir))
        for k in APP_MODULES:
            sys.modules.pop(k, None)
        sys.modules.update(saved)
    return data, mock_data, sponsor_rules


portal_data, portal_mock, sr = _load(SPONSOR_DIR)


def test_both_apps_ship_the_same_sponsor_rules():
    assert (SPONSOR_DIR / "sponsor_rules.py").read_text() == (STAFF_DIR / "sponsor_rules.py").read_text()


def test_both_apps_ship_the_same_look():
    for name in ("ui.py", ".streamlit/config.toml"):
        assert (SPONSOR_DIR / name).read_text() == (STAFF_DIR / name).read_text(), name


def test_rules_copy_matches_src():
    for name in ("PACKAGES", "PACKAGE_LABEL", "ASSETS", "CONTACT_LABEL", "IMPRESSION_COMPONENTS",
                 "LIST_PRICE_CHF_MONTH", "TERM_DISCOUNT", "RENEWAL_WINDOW_DAYS", "ALL_SPONSORS", "ACTIVATION_TYPES",
                 "ACTIVATION_LABEL", "GOLD_CONTRACT_COLUMNS", "DELIVERY_COLUMNS", "ENGAGEMENT_COLUMNS",
                 "LEAGUE_ASSET", "BAR_ASSET"):
        assert getattr(sr, name) == getattr(sp, name), name
    assert sr.K_ANONYMITY_MIN == schemas.K_ANONYMITY_MIN
    assert sr.SHOW_COURTS == tuple(pr.SHOW_COURTS)
    assert {pr.HALL_ZONE[c] for c in pr.SHOW_COURTS} == {sr.SHOW_COURT_HALL}
    assert (sr.MAIN_HALL, sr.WEST_HALL) == (pr.MAIN_HALL, pr.WEST_HALL)
    assert sr.METRICS_COLUMNS == schemas.column_names(schemas.GOLD["sponsor_metrics"])


def _metrics_from(v: pd.DataFrame) -> pd.DataFrame:
    """gold.sponsor_metrics rebuilt in pandas from visits (same grouping as the pipeline)."""
    v = v.assign(month=v["date"].map(lambda d: date(d.year, d.month, 1)),
                 show_court=v["court_id"].isin(pr.SHOW_COURTS).map({True: "show_court", False: "standard_court"}))
    rows = []
    for group in ("time_band", "hall_zone", "show_court"):
        for (m, key), g in v.groupby(["month", group]):
            rows.append((m, group, key, g["player_key"].nunique(), len(g),
                         int(g.drop_duplicates("booking_id")["persons"].sum()), 0.0, False))
    return pd.DataFrame(rows, columns=sr.METRICS_COLUMNS)


@pytest.fixture(scope="module")
def world():
    bronze, w, _ = generator.generate(20261123, AS_OF)
    v = sp.visits(bronze["bookings"], bronze["booking_participants"], bronze["check_ins"], w.calendar, "player_id")
    return w, v, _metrics_from(v)


def test_media_kit_estimate_from_sponsor_metrics_matches_src(world):
    w, v, metrics = world
    history_end = AS_OF - timedelta(days=1)
    for package, asset in sr.lines():
        app = sr.monthly_estimate(metrics, package, asset)
        src = sp.media_kit_estimate(v, package, asset, w.window_start, history_end)
        if package == sr.SHOW_COURT:  # the media kit only knows the show-court average
            assert app == pytest.approx(src, rel=0.25), asset
        else:
            assert app == pytest.approx(src), (package, asset)


def test_quote_maths_and_proposal_csv(world):
    metrics = world[2]
    picks = [(sr.SHOW_COURT, "Court_03"), (sr.BAR_SHOP, sr.BAR_ASSET)]
    q = sr.quote(metrics, picks, 12)
    assert list(q.columns) == sr.QUOTE_COLUMNS and len(q) == 2
    assert (q["price_chf_month"] == (q["list_price_chf_month"] * 0.9).round()).all()
    assert (q["total_chf"] == q["price_chf_month"] * 12).all()
    assert (q["impressions_month"] % 100 == 0).all() and (q["impressions_month"] > 0).all()
    assert q["cpm_chf"].iloc[0] == pytest.approx(q["price_chf_month"].iloc[0] / q["impressions_month"].iloc[0] * 1000,
                                                 abs=0.01)
    tot = sr.quote_total(q)
    assert tot["price_chf_month"] == q["price_chf_month"].sum()
    csv = sr.proposal_csv(q, AS_OF).decode()
    assert csv.startswith("# B4L Fondation") and "\nTOTAL," in csv and "Court_03" in csv
    assert sr.quote(metrics, picks, 6)["term_discount"].eq(0).all()


def test_pacing_and_unsold():
    d = portal_mock.delivery(AS_OF)
    p = sr.pacing(d).set_index("contract_id")
    last = d.iloc[-1]
    assert p.loc["C001", "delivered"] == last["cum_impressions_delivered"]
    assert p.loc["C001", "pace"] == pytest.approx(last["cum_impressions_delivered"] / last["cum_impressions_promised"])
    c = portal_mock.contracts(AS_OF)
    free = sr.unsold(c)
    assert len(free) == len(sr.lines()) - 1 and "Court_01" not in set(free["asset"])
    assert sr.show(None) == f"<{sr.K_ANONYMITY_MIN}" and sr.show(12345) == "12'345"


def test_portal_mock_frames_match_gold_schemas():
    m = portal_data.MockPortal(AS_OF)
    assert list(m.metrics().columns) == schemas.column_names(schemas.GOLD["sponsor_metrics"])
    assert list(m.my_contracts().columns) == schemas.column_names(schemas.SPONSOR_GOLD["sponsor_contracts"])
    assert list(m.my_delivery().columns) == schemas.column_names(schemas.SPONSOR_GOLD["sponsor_delivery_monthly"])
    assert list(m.my_engagement().columns) == schemas.column_names(
        schemas.SPONSOR_GOLD["sponsor_engagement_monthly"])
    assert set(m.my_contracts()["sponsor_id"]) == {"SP001"}
    assert len(sr.full_months(m.metrics())) == 4
    assert [ok for _, _, ok, _ in m.app_access()] == [True, False, False]


def test_staff_mock_sponsor_frames():
    staff_data, staff_mock, _ = _load(STAFF_DIR)
    b = staff_data.MockBackend(AS_OF)
    c, d, e = b.sponsor_contracts(), b.sponsor_delivery(), b.sponsor_engagement()
    assert list(c.columns) == sr.GOLD_CONTRACT_COLUMNS and len(c) == len(sp.CONTRACTS)
    assert list(d.columns) == sr.DELIVERY_COLUMNS and list(e.columns) == sr.ENGAGEMENT_COLUMNS
    p = sr.pacing(d).merge(c, on="contract_id")
    assert (p["behind"] & p["renewal_due"]).any()


def test_portal_queries_use_user_identity_for_reporting():
    src = (SPONSOR_DIR / "data.py").read_text()
    for table in sp.FILTERED_TABLES:
        assert f'self._user(f"SELECT * FROM {{self.s.gold}}.{table}' in src.replace("\n            ", ""), table
    assert 'self._app(f"SELECT * FROM {self.s.gold}.sponsor_metrics' in src
