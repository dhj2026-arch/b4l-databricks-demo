"""Deterministic mock frames for the Sponsor Portal (B4L_USE_MOCK=true): one sponsor, Banque Léman (SP001)."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

import sponsor_rules as sr

SEGMENTS = ("adult_member", "junior", "corporate", "senior", "casual")
AGE_BANDS = ("<18", "18-29", "30-44", "45-64", "65+")
TIME_BANDS = ("morning", "lunch", "afternoon", "evening", "weekend")
SEASON = {6: 0.8, 7: 0.65, 8: 0.75, 9: 0.95, 10: 1.0, 11: 1.05, 12: 0.9, 1: 1.0, 2: 1.0, 3: 1.0, 4: 0.95, 5: 0.9}


def _month(d: date, back: int) -> date:
    m = d.year * 12 + d.month - 1 - back
    return date(m // 12, m % 12 + 1, 1)


def months(as_of: date, n: int = 6) -> list[date]:
    return [_month(as_of, i) for i in range(n - 1, -1, -1)]


def _partial(m: date, as_of: date, first: date) -> float:
    if m == first:
        return 0.75
    if (m.year, m.month) == (as_of.year, as_of.month):
        return (as_of.day - 1) / 30
    return 1.0


def sponsor_metrics(as_of: date) -> pd.DataFrame:
    rng = np.random.default_rng(81)
    ms = months(as_of)
    share = {
        "segment": dict(zip(SEGMENTS, (0.42, 0.14, 0.22, 0.07, 0.15))),
        "age_band": dict(zip(AGE_BANDS, (0.13, 0.27, 0.33, 0.25, 0.002))),
        "time_band": dict(zip(TIME_BANDS, (0.10, 0.14, 0.12, 0.38, 0.26))),
        "hall_zone": {sr.MAIN_HALL: 0.52, sr.WEST_HALL: 0.48},
        "show_court": {"show_court": 0.27, "standard_court": 0.73},
    }
    rows = []
    for m in ms:
        f = SEASON[m.month] * _partial(m, as_of, ms[0])
        visits_total, players_total = 9000 * f, 2600 * f
        for group, keys in share.items():
            for key, s in keys.items():
                players = int(players_total * s * rng.uniform(0.95, 1.05))
                visits = int(visits_total * s * rng.uniform(0.97, 1.03))
                hidden = players < sr.K_ANONYMITY_MIN
                persons = int(visits * 0.58)
                rows.append((m, group, key, None if hidden else players, None if hidden else visits,
                             None if hidden else persons, None if hidden else round(visits / 3.6, 1), hidden))
    df = pd.DataFrame(rows, columns=sr.METRICS_COLUMNS)
    for c in ("unique_players", "player_visits", "check_in_persons"):
        df[c] = df[c].astype("Int64")
    return df


def contracts(as_of: date) -> pd.DataFrame:
    start = _month(as_of, 8)
    end = _month(as_of, -4) - timedelta(days=1)
    days = (end - as_of).days
    return pd.DataFrame([{
        "sponsor_id": "SP001", "sponsor_name": "Banque Léman", "sector": "Banking", "contract_id": "C001",
        "package": sr.SHOW_COURT, "package_label": sr.PACKAGE_LABEL[sr.SHOW_COURT], "asset": sr.SHOW_COURTS[0],
        "start_date": start, "end_date": end, "months": 12, "price_chf_month": 1350.0, "contract_value_chf": 16200.0,
        "promised_impressions_month": 6600.0, "status": "active", "days_to_end": days,
        "renewal_due": days <= sr.RENEWAL_WINDOW_DAYS,
    }], columns=sr.GOLD_CONTRACT_COLUMNS)


def delivery(as_of: date) -> pd.DataFrame:
    rows, cum_d, cum_p = [], 0, 0
    ms = months(as_of)
    for m in ms:
        nxt = _month(m, -1)
        month_days = (nxt - m).days
        days = month_days if m not in (ms[0], ms[-1]) else (month_days - 7 if m == ms[0] else as_of.day - 1)
        delivered = round(6600 * SEASON[m.month] * 1.06 * days / month_days)
        promised = round(6600 * days / month_days)
        cum_d, cum_p = cum_d + delivered, cum_p + promised
        players = int(delivered / 3.4)
        rows.append(("SP001", "C001", m, days, days < month_days, round(delivered / 13.5), players, delivered,
                     promised, delivered / promised, cum_d, cum_p, False))
    return pd.DataFrame(rows, columns=sr.DELIVERY_COLUMNS)


def engagement(as_of: date) -> pd.DataFrame:
    rows = []
    for i, m in enumerate(months(as_of)):
        qr = (7, 10, 16, 25, 21, 15)[i % 6]
        rows.append(("SP001", "C001", m, sr.QR_SCAN, None if qr < 10 else qr, None if qr < 10 else qr,
                     None if qr < 10 else qr, None, qr < 10))
        if i in (0, 3, 5):
            n = (112, 215, 150)[(0, 3, 5).index(i)]
            rows.append(("SP001", "C001", m, sr.EVENT_DAY, 1, n, None, None, False))
    return pd.DataFrame(rows, columns=sr.ENGAGEMENT_COLUMNS)
