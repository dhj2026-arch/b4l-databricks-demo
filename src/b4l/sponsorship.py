"""Sponsorship: packages, impression model, fictitious contracts and activations, and the gold reporting tables.

Used by the generator (bronze sponsors, contracts, activations), 07_setup_sponsors.py (gold delivery and
engagement, row filter) and, through copies checked by tests, the sponsor portal and the staff app.
`[ASSUMPTION]` Impressions per contact, list prices and the contracts are illustrative, not B4L figures.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import numpy as np
import pandas as pd

from b4l import pipeline_helpers as ph
from b4l import pricing_rules as pr
from b4l.schemas import K_ANONYMITY_MIN

SHOW_COURT, LUNCH_LEAGUE, BANNERS, BAR_SHOP = "show_court_naming", "lunch_league_title", "perimeter_banners", "bar_shop"
PACKAGES = (SHOW_COURT, LUNCH_LEAGUE, BANNERS, BAR_SHOP)
PACKAGE_LABEL = {
    SHOW_COURT: "Show-court naming rights",
    LUNCH_LEAGUE: "Corporate Lunch League title sponsor",
    BANNERS: "Perimeter banners (one hall)",
    BAR_SHOP: "Bar & shop partner",
}
LEAGUE_ASSET, BAR_ASSET = "Corporate Lunch League", "Bar & shop"
ASSETS = {
    SHOW_COURT: tuple(pr.SHOW_COURTS),
    LUNCH_LEAGUE: (LEAGUE_ASSET,),
    BANNERS: (pr.MAIN_HALL, pr.WEST_HALL),
    BAR_SHOP: (BAR_ASSET,),
}
COURT, HALL, LUNCH, RECEPTION = "court_visits", "hall_visits", "lunch_visits", "reception_persons"
CONTACT_LABEL = {
    COURT: "player visits on the named court",
    HALL: "player visits in the hall",
    LUNCH: "player visits at weekday lunch (11:30-13:30)",
    RECEPTION: "people checked in at reception",
}
# [ASSUMPTION] Impressions per contact. A named court: its name on signage, scoreboard and booking confirmation for
# players on it, and seen by everyone in the hall. League: fixtures, results and kit at weekday lunch. Banners: seen
# while playing in the hall. Bar & shop: every visitor. The first component is the package's main contact.
IMPRESSION_COMPONENTS = {
    SHOW_COURT: ((COURT, 3.0), (HALL, 1.0)),
    LUNCH_LEAGUE: ((LUNCH, 5.0),),
    BANNERS: ((HALL, 2.0),),
    BAR_SHOP: ((RECEPTION, 1.5),),
}
LIST_PRICE_CHF_MONTH = {SHOW_COURT: 1500.0, LUNCH_LEAGUE: 1500.0, BANNERS: 1200.0, BAR_SHOP: 700.0}
TERM_DISCOUNT = {6: 0.0, 12: 0.10, 24: 0.15}
RENEWAL_WINDOW_DAYS = 90
ALL_SPONSORS = "*"

QR_SCAN, PROMO, LEAGUE_MATCH, EVENT_DAY = "qr_scan", "promo_redemption", "league_match", "event_day"
ACTIVATION_TYPES = (QR_SCAN, PROMO, LEAGUE_MATCH, EVENT_DAY)
ACTIVATION_LABEL = {QR_SCAN: "QR-code scans", PROMO: "Promo-code redemptions", LEAGUE_MATCH: "League matches",
                    EVENT_DAY: "Event days"}

SPONSORS = [
    ("SP001", "Banque Léman", "Banking"),
    ("SP002", "Volant Sports", "Sports retail"),
    ("SP003", "Café du Lac", "Food & beverage"),
    ("SP004", "Nexa Tech", "Technology"),
    ("SP005", "Vaud Énergie", "Energy"),
]
# (contract_id, sponsor_id, package, asset, start month offset from the snapshot month, months, CHF per month,
#  promise factor = promised impressions / media-kit estimate, activations per contact {type: rate})
CONTRACTS = [
    ("C001", "SP001", SHOW_COURT, pr.SHOW_COURTS[0], -8, 12, 1350.0, 1.00, {QR_SCAN: 0.03}),
    ("C002", "SP002", BANNERS, pr.MAIN_HALL, -5, 7, 1200.0, 1.12, {QR_SCAN: 0.008, PROMO: 0.012}),
    ("C003", "SP003", BAR_SHOP, BAR_ASSET, -10, 12, 630.0, 0.95, {PROMO: 0.05}),
    ("C004", "SP004", LUNCH_LEAGUE, LEAGUE_ASSET, -2, 10, 1500.0, 1.00, {}),
    ("C005", "SP005", SHOW_COURT, pr.SHOW_COURTS[1], -4, 12, 1350.0, 0.90, {QR_SCAN: 0.025}),
]
PROMO_AMOUNT_CHF = {BANNERS: (15.0, 60.0), BAR_SHOP: (4.0, 12.0)}
EVENT_DAYS = {"C001": ("Banque Léman family day", 110, 220)}  # contract: (name, min, max attendance)
EVENT_EVERY_DAYS = 70

CONTRACT_COLUMNS = ["contract_id", "sponsor_id", "package", "asset", "start_date", "end_date", "price_chf_month",
                    "promised_impressions_month"]
ACTIVATION_COLUMNS = ["activation_id", "contract_id", "activation_type", "activation_ref", "activation_ts",
                      "player_key", "persons", "amount_chf"]
GOLD_CONTRACT_COLUMNS = ["sponsor_id", "sponsor_name", "sector", "contract_id", "package", "package_label", "asset",
                         "start_date", "end_date", "months", "price_chf_month", "contract_value_chf",
                         "promised_impressions_month", "status", "days_to_end", "renewal_due"]
DELIVERY_COLUMNS = ["sponsor_id", "contract_id", "month", "days_covered", "is_partial_month", "basis_contacts",
                    "unique_players", "impressions_delivered", "impressions_promised", "delivery_pct",
                    "cum_impressions_delivered", "cum_impressions_promised", "suppressed"]
ENGAGEMENT_COLUMNS = ["sponsor_id", "contract_id", "month", "activation_type", "activations", "participants",
                      "unique_players", "amount_chf", "suppressed"]
ACCESS_COLUMNS = ["principal", "sponsor_id", "note"]


def _add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


def contract_dates(as_of: date, start_offset: int, months: int) -> tuple[date, date]:
    start = _add_months(date(as_of.year, as_of.month, 1), start_offset)
    return start, _add_months(start, months) - timedelta(days=1)


# ---------------------------------------------------------------- contacts (the impression basis)

def visits(bookings: pd.DataFrame, participants: pd.DataFrame, check_ins: pd.DataFrame, calendar: pd.DataFrame,
           player_col: str) -> pd.DataFrame:
    """One row per player on court for completed bookings, with hall, time band and the booking's check-in persons.

    bookings: booking_id, court_id, start_ts, status; participants: booking_id + player_col;
    check_ins: booking_id, persons; calendar: date, day_type.
    """
    b = bookings.loc[bookings["status"] == "completed", ["booking_id", "court_id", "start_ts"]].copy()
    b["start_ts"] = pd.to_datetime(b["start_ts"])
    b["date"] = b["start_ts"].dt.date
    day_type = dict(zip(pd.to_datetime(calendar["date"]).dt.date, calendar["day_type"]))
    minute = b["start_ts"].dt.hour * 60 + b["start_ts"].dt.minute
    weekend = b["date"].map(day_type).eq("weekend_holiday")
    bands = [label for _, label in ph.TIME_BANDS]
    b["time_band"] = np.where(weekend, ph.WEEKEND_TIME_BAND,
                              np.select([minute < u for u, _ in ph.TIME_BANDS], bands, ph.LAST_TIME_BAND))
    b["hall_zone"] = b["court_id"].map(pr.HALL_ZONE)
    persons = check_ins.groupby("booking_id")["persons"].sum()
    b["persons"] = b["booking_id"].map(persons).fillna(0).astype(int)
    v = participants[["booking_id", player_col]].rename(columns={player_col: "player_key"}).merge(b, on="booking_id")
    return v.reset_index(drop=True)


def asset_hall(package: str, asset: str) -> str | None:
    return pr.HALL_ZONE[asset] if package == SHOW_COURT else asset if package == BANNERS else None


def component_visits(v: pd.DataFrame, component: str, package: str, asset: str) -> pd.DataFrame:
    if component == COURT:
        return v[v["court_id"] == asset]
    if component == HALL:
        return v[v["hall_zone"] == asset_hall(package, asset)]
    if component == LUNCH:
        return v[v["time_band"] == "lunch"]
    return v


def component_count(frame: pd.DataFrame, component: str) -> float:
    """People checked in count once per booking; the other components count player visits."""
    if component == RECEPTION:
        return float(frame.drop_duplicates("booking_id")["persons"].sum())
    return float(len(frame))


def contacts_for(v: pd.DataFrame, package: str, asset: str) -> pd.DataFrame:
    """The visits of the package's main contact (activations are drawn from these)."""
    return component_visits(v, IMPRESSION_COMPONENTS[package][0][0], package, asset)


def reach(v: pd.DataFrame, package: str, asset: str) -> tuple[float, float, int]:
    """(impressions, main-contact count, distinct players reached) for a frame of visits."""
    impressions, main, players = 0.0, 0.0, set()
    for i, (component, weight) in enumerate(IMPRESSION_COMPONENTS[package]):
        f = component_visits(v, component, package, asset)
        n = component_count(f, component)
        impressions += weight * n
        main = n if i == 0 else main
        players.update(f["player_key"].dropna().unique())
    return impressions, main, len(players)


def _covered(month: date, start: date, end: date, history_end: date) -> int:
    nxt = _add_months(month, 1)
    lo, hi = max(month, start), min(nxt - timedelta(days=1), end, history_end)
    return max(0, (hi - lo).days + 1)


def media_kit_estimate(v: pd.DataFrame, package: str, asset: str, window_start: date, history_end: date) -> float:
    """Average monthly impressions over the full months of history, as a media kit would quote."""
    months, m = [], _add_months(window_start, 1) if window_start.day > 1 else window_start
    while _add_months(m, 1) - timedelta(days=1) <= history_end:
        sel = v[(v["start_ts"] >= pd.Timestamp(m)) & (v["start_ts"] < pd.Timestamp(_add_months(m, 1)))]
        months.append(reach(sel, package, asset)[0])
        m = _add_months(m, 1)
    return float(np.mean(months)) if months else 0.0


# ---------------------------------------------------------------- bronze generation

def generate(v: pd.DataFrame, as_of: date, window_start: date, seed: int) -> dict[str, pd.DataFrame]:
    """Sponsors, contracts (promised impressions from the media-kit estimate) and activations drawn from visits.

    v: visits() with player_col = the bronze player id.
    """
    rng = np.random.default_rng([seed, 81])
    history_end = as_of - timedelta(days=1)
    contracts, acts = [], []
    for cid, sid, package, asset, offset, months, price, promise, rates in CONTRACTS:
        start, end = contract_dates(as_of, offset, months)
        est = media_kit_estimate(v, package, asset, window_start, history_end)
        contracts.append((cid, sid, package, asset, start, end, price, float(round(est * promise, -2))))
        live = contacts_for(v, package, asset)
        live = live[(live["date"] >= max(start, window_start)) & (live["date"] <= min(end, history_end))]
        for kind, rate in rates.items():
            hit = live[rng.random(len(live)) < rate]
            if package == BAR_SHOP or kind == PROMO:
                lo, hi = PROMO_AMOUNT_CHF.get(package, (5.0, 20.0))
                amount = np.round(rng.uniform(lo, hi, len(hit)), 2)
            else:
                amount = np.full(len(hit), np.nan)
            offset_min = pd.to_timedelta(rng.integers(5, 75, len(hit)), unit="m")
            for i, r in enumerate(hit.itertuples(index=False)):
                acts.append((cid, kind, None, r.start_ts + offset_min[i], r.player_key, 1, amount[i]))
        if package == LUNCH_LEAGUE:
            # League matches: weekday-lunch doubles; every player on court takes part.
            m = live.groupby("booking_id").filter(lambda g: len(g) == 4)
            m = m[m["start_ts"].dt.weekday.isin([1, 3])]
            for r in m.itertuples(index=False):
                acts.append((cid, LEAGUE_MATCH, r.booking_id, r.start_ts, r.player_key, 1, np.nan))
        if cid in EVENT_DAYS:
            name, lo, hi = EVENT_DAYS[cid]
            d = max(start, window_start) + timedelta(days=14)
            while d <= min(end, history_end):
                sat = d + timedelta(days=(5 - d.weekday()) % 7)
                if sat <= min(end, history_end):
                    acts.append((cid, EVENT_DAY, f"EV-{cid}-{sat:%Y%m%d}", pd.Timestamp(sat) + pd.Timedelta(hours=10),
                                 None, int(rng.integers(lo, hi)), np.nan))
                d += timedelta(days=EVENT_EVERY_DAYS)
    a = pd.DataFrame(acts, columns=["contract_id", "activation_type", "activation_ref", "activation_ts", "player_key",
                                    "persons", "amount_chf"])
    a = a.sort_values(["activation_ts", "contract_id", "activation_type"], kind="stable").reset_index(drop=True)
    a["activation_id"] = [f"A{i + 1:06d}" for i in range(len(a))]
    a["activation_ref"] = a["activation_ref"].fillna(a["activation_id"])
    return {
        "sponsors": pd.DataFrame(SPONSORS, columns=["sponsor_id", "sponsor_name", "sector"]),
        "sponsor_contracts": pd.DataFrame(contracts, columns=CONTRACT_COLUMNS),
        "sponsor_activations": a[ACTIVATION_COLUMNS],
    }


# ---------------------------------------------------------------- gold

def gold_contracts(sponsors: pd.DataFrame, contracts: pd.DataFrame, as_of: date) -> pd.DataFrame:
    c = contracts.merge(sponsors, on="sponsor_id")
    start, end = pd.to_datetime(c["start_date"]).dt.date, pd.to_datetime(c["end_date"]).dt.date
    c["start_date"], c["end_date"] = start, end
    c["months"] = [(e.year - s.year) * 12 + e.month - s.month + 1 for s, e in zip(start, end)]
    c["package_label"] = c["package"].map(PACKAGE_LABEL)
    c["contract_value_chf"] = c["price_chf_month"] * c["months"]
    c["status"] = np.where(start > as_of, "upcoming", np.where(end < as_of, "ended", "active"))
    c["days_to_end"] = [(e - as_of).days for e in end]
    c["renewal_due"] = (c["status"] == "active") & (c["days_to_end"] <= RENEWAL_WINDOW_DAYS)
    return c[GOLD_CONTRACT_COLUMNS].sort_values("contract_id").reset_index(drop=True)


def _months(start: date, end: date) -> list[date]:
    out, m = [], date(start.year, start.month, 1)
    while m <= end:
        out.append(m)
        m = _add_months(m, 1)
    return out


def delivery_monthly(contracts: pd.DataFrame, v: pd.DataFrame, as_of: date, window_start: date) -> pd.DataFrame:
    """Per contract and month of history: impressions delivered vs promised (pro rata of the days covered)."""
    history_end = as_of - timedelta(days=1)
    rows = []
    for c in contracts.itertuples(index=False):
        start, end = pd.Timestamp(c.start_date).date(), pd.Timestamp(c.end_date).date()
        lo, hi = max(start, window_start), min(end, history_end)
        if lo > hi:
            continue
        cum_d = cum_p = 0.0
        for m in _months(lo, hi):
            days = _covered(m, lo, end, history_end)
            month_days = (_add_months(m, 1) - m).days
            sel = v[(v["date"] >= max(m, lo)) & (v["date"] <= min(_add_months(m, 1) - timedelta(days=1), hi))]
            delivered, b, players = reach(sel, c.package, c.asset)
            promised = c.promised_impressions_month * days / month_days
            cum_d, cum_p = cum_d + delivered, cum_p + promised
            rows.append((c.sponsor_id, c.contract_id, m, days, days < month_days, b, players, round(delivered),
                         round(promised), delivered / promised if promised else None, round(cum_d), round(cum_p),
                         players < K_ANONYMITY_MIN))
    df = pd.DataFrame(rows, columns=DELIVERY_COLUMNS)
    hidden = df["suppressed"]
    for col in ("basis_contacts", "unique_players", "impressions_delivered", "delivery_pct",
                "cum_impressions_delivered"):
        df[col] = df[col].astype(object).where(~hidden, None)
    return df


def engagement_monthly(contracts: pd.DataFrame, activations: pd.DataFrame) -> pd.DataFrame:
    """Per contract, month and activation type; cells with fewer than K_ANONYMITY_MIN people are suppressed."""
    a = activations.merge(contracts[["contract_id", "sponsor_id"]], on="contract_id")
    if a.empty:
        return pd.DataFrame(columns=ENGAGEMENT_COLUMNS)
    a["month"] = pd.to_datetime(a["activation_ts"]).dt.date.map(lambda d: date(d.year, d.month, 1))
    g = a.groupby(["sponsor_id", "contract_id", "month", "activation_type"])
    df = g.agg(activations=("activation_ref", "nunique"), participants=("persons", "sum"),
               unique_players=("player_key", "nunique"), amount_chf=("amount_chf", "sum")).reset_index()
    df["amount_chf"] = df["amount_chf"].round(2)
    event = df["activation_type"] == EVENT_DAY
    df["unique_players"] = df["unique_players"].astype(object).where(~event, None)
    df["suppressed"] = np.where(event, df["participants"] < K_ANONYMITY_MIN, pd.to_numeric(df["unique_players"]).fillna(0)
                                < K_ANONYMITY_MIN)
    for col in ("activations", "participants", "unique_players", "amount_chf"):
        df[col] = df[col].astype(object).where(~df["suppressed"], None)
    df.loc[df["activation_type"].isin([QR_SCAN, LEAGUE_MATCH, EVENT_DAY]), "amount_chf"] = None
    return df[ENGAGEMENT_COLUMNS].sort_values(["contract_id", "month", "activation_type"]).reset_index(drop=True)


# ---------------------------------------------------------------- access (row filter)

def access_rows(demo_user: str, demo_sponsor: str, staff_principal: str | None) -> pd.DataFrame:
    rows = [(demo_user, demo_sponsor, "demo sponsor user")]
    if staff_principal:
        rows.append((staff_principal, ALL_SPONSORS, "staff app (B4L commercial view)"))
    return pd.DataFrame(rows, columns=ACCESS_COLUMNS)


def _ident(*parts: str) -> None:
    for p in parts:
        if not re.fullmatch(r"[A-Za-z0-9_]+", p):
            raise ValueError(f"Invalid identifier: {p!r}")


def visible_fn_sql(catalog: str, schema_prefix: str) -> str:
    """sponsor_visible_to(principal, sponsor_id): the rule, testable for any principal."""
    _ident(catalog, schema_prefix)
    gold = f"`{catalog}`.`{schema_prefix}_gold`"
    return f"""CREATE OR REPLACE FUNCTION {gold}.sponsor_visible_to(principal STRING, sponsor_id STRING)
RETURNS BOOLEAN
COMMENT 'True when the principal is mapped to the sponsor (or to all sponsors) in sponsor_access'
RETURN EXISTS (
  SELECT 1 FROM {gold}.sponsor_access a
  WHERE a.principal = sponsor_visible_to.principal
    AND (a.sponsor_id = sponsor_visible_to.sponsor_id OR a.sponsor_id = '{ALL_SPONSORS}')
)"""


def row_filter_fn_sql(catalog: str, schema_prefix: str) -> str:
    _ident(catalog, schema_prefix)
    gold = f"`{catalog}`.`{schema_prefix}_gold`"
    return f"""CREATE OR REPLACE FUNCTION {gold}.sponsor_row_filter(sponsor_id STRING)
RETURNS BOOLEAN
COMMENT 'Row filter for the sponsor reporting tables: each signed-in user sees only their own sponsor'
RETURN {gold}.sponsor_visible_to(current_user(), sponsor_id)"""


FILTERED_TABLES = ("sponsor_contracts", "sponsor_delivery_monthly", "sponsor_engagement_monthly")
