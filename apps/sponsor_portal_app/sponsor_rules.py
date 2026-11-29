"""Sponsorship packages, the impression model and quote maths (copy of src/b4l/sponsorship.py constants).

The same file ships in apps/sponsor_portal_app and apps/staff_ops_app; tests/test_sponsor_app.py keeps the copies
identical and in line with src/b4l. No Streamlit import.
"""

from __future__ import annotations

import pandas as pd

K_ANONYMITY_MIN = 10
SHOW_COURTS = ("Court_01", "Court_02", "Court_03", "Court_04")
MAIN_HALL, WEST_HALL = "Main Hall", "West Hall"
SHOW_COURT_HALL = MAIN_HALL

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
    SHOW_COURT: SHOW_COURTS,
    LUNCH_LEAGUE: (LEAGUE_ASSET,),
    BANNERS: (MAIN_HALL, WEST_HALL),
    BAR_SHOP: (BAR_ASSET,),
}
COURT, HALL, LUNCH, RECEPTION = "court_visits", "hall_visits", "lunch_visits", "reception_persons"
CONTACT_LABEL = {
    COURT: "player visits on the named court",
    HALL: "player visits in the hall",
    LUNCH: "player visits at weekday lunch (11:30-13:30)",
    RECEPTION: "people checked in at reception",
}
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

GOLD_CONTRACT_COLUMNS = ["sponsor_id", "sponsor_name", "sector", "contract_id", "package", "package_label", "asset",
                         "start_date", "end_date", "months", "price_chf_month", "contract_value_chf",
                         "promised_impressions_month", "status", "days_to_end", "renewal_due"]
DELIVERY_COLUMNS = ["sponsor_id", "contract_id", "month", "days_covered", "is_partial_month", "basis_contacts",
                    "unique_players", "impressions_delivered", "impressions_promised", "delivery_pct",
                    "cum_impressions_delivered", "cum_impressions_promised", "suppressed"]
ENGAGEMENT_COLUMNS = ["sponsor_id", "contract_id", "month", "activation_type", "activations", "participants",
                      "unique_players", "amount_chf", "suppressed"]
METRICS_COLUMNS = ["month", "metric_group", "metric_key", "unique_players", "player_visits", "check_in_persons",
                   "court_hours", "suppressed"]

BEHIND_PACE = 0.95  # cumulative delivered / promised below this is flagged as under-delivering


def asset_hall(package: str, asset: str) -> str | None:
    return SHOW_COURT_HALL if package == SHOW_COURT else asset if package == BANNERS else None


def lines() -> list[tuple[str, str]]:
    """Every sellable (package, asset)."""
    return [(p, a) for p in PACKAGES for a in ASSETS[p]]


def line_label(package: str, asset: str) -> str:
    return PACKAGE_LABEL[package] if len(ASSETS[package]) == 1 else f"{PACKAGE_LABEL[package]} · {asset}"


# ---------------------------------------------------------------- media kit (from gold.sponsor_metrics)

def full_months(metrics: pd.DataFrame) -> list:
    """Months strictly between the first (partial) and the current (partial) month of sponsor_metrics."""
    months = sorted(metrics["month"].dropna().unique())
    return months[1:-1] if len(months) > 2 else months


def _visits(metrics: pd.DataFrame, group: str, key: str) -> pd.Series:
    m = metrics[(metrics["metric_group"] == group) & (metrics["metric_key"] == key)]
    return m.set_index("month")["player_visits"].astype(float)


def monthly_contacts(metrics: pd.DataFrame) -> pd.DataFrame:
    """Per month: the contact counts the impression model uses (per show court, per hall, lunch, reception)."""
    halls = metrics[metrics["metric_group"] == "hall_zone"]
    out = pd.DataFrame(index=sorted(metrics["month"].dropna().unique()))
    out[COURT] = _visits(metrics, "show_court", "show_court") / len(SHOW_COURTS)
    out[MAIN_HALL] = _visits(metrics, "hall_zone", MAIN_HALL)
    out[WEST_HALL] = _visits(metrics, "hall_zone", WEST_HALL)
    out[LUNCH] = _visits(metrics, "time_band", "lunch")
    out[RECEPTION] = halls.groupby("month")["check_in_persons"].sum(min_count=1).astype(float)
    out.index.name = "month"
    return out


def impressions_from_contacts(contacts: pd.DataFrame, package: str, asset: str) -> pd.Series:
    total = pd.Series(0.0, index=contacts.index)
    for component, weight in IMPRESSION_COMPONENTS[package]:
        col = asset_hall(package, asset) if component == HALL else component
        total = total + weight * contacts[col]
    return total


def monthly_estimate(metrics: pd.DataFrame, package: str, asset: str) -> float:
    """Average monthly impressions over the full months (what the media kit quotes)."""
    contacts = monthly_contacts(metrics)
    est = impressions_from_contacts(contacts.loc[full_months(metrics)], package, asset)
    return float(est.mean()) if len(est) else 0.0


def quote(metrics: pd.DataFrame, picks: list[tuple[str, str]], term_months: int) -> pd.DataFrame:
    """One proposal line per (package, asset): indicative impressions, price and cost per 1,000 impressions."""
    disc = TERM_DISCOUNT[term_months]
    rows = []
    for package, asset in picks:
        imp = round(monthly_estimate(metrics, package, asset), -2)
        price = round(LIST_PRICE_CHF_MONTH[package] * (1 - disc))
        rows.append({
            "package": PACKAGE_LABEL[package], "asset": asset, "term_months": term_months,
            "impressions_month": int(imp), "list_price_chf_month": LIST_PRICE_CHF_MONTH[package],
            "term_discount": disc, "price_chf_month": float(price), "total_chf": float(price * term_months),
            "impressions_term": int(imp * term_months),
            "cpm_chf": round(price / imp * 1000, 2) if imp else None,
        })
    return pd.DataFrame(rows, columns=QUOTE_COLUMNS)


QUOTE_COLUMNS = ["package", "asset", "term_months", "impressions_month", "list_price_chf_month", "term_discount",
                 "price_chf_month", "total_chf", "impressions_term", "cpm_chf"]


def quote_total(q: pd.DataFrame) -> dict:
    price, imp = float(q["price_chf_month"].sum()), int(q["impressions_month"].sum())
    return {"price_chf_month": price, "total_chf": float(q["total_chf"].sum()), "impressions_month": imp,
            "cpm_chf": round(price / imp * 1000, 2) if imp else None}


def proposal_csv(q: pd.DataFrame, as_of) -> bytes:
    out = q.copy()
    out.loc[len(out)] = {"package": "TOTAL", **quote_total(q), "impressions_term": int(q["impressions_term"].sum())}
    header = (f"# B4L Fondation - indicative sponsorship proposal ({as_of}). Prices in CHF excl. VAT; impressions are "
              "estimates from completed bookings (see Methodology).\n")
    return (header + out.to_csv(index=False)).encode("utf-8")


# ---------------------------------------------------------------- delivery and pacing

def pacing(delivery: pd.DataFrame) -> pd.DataFrame:
    """Per contract: cumulative delivered vs promised to date and the pace ratio."""
    if delivery.empty:
        return pd.DataFrame(columns=["contract_id", "delivered", "promised", "pace", "behind"])
    last = delivery.sort_values("month").groupby("contract_id").last().reset_index()
    out = pd.DataFrame({
        "contract_id": last["contract_id"],
        "delivered": pd.to_numeric(last["cum_impressions_delivered"], errors="coerce"),
        "promised": pd.to_numeric(last["cum_impressions_promised"], errors="coerce"),
    })
    out["pace"] = out["delivered"] / out["promised"]
    out["behind"] = out["pace"] < BEHIND_PACE
    return out


def unsold(contracts: pd.DataFrame) -> pd.DataFrame:
    """Sellable lines without an active or upcoming contract."""
    taken = set(zip(contracts.loc[contracts["status"] != "ended", "package"],
                    contracts.loc[contracts["status"] != "ended", "asset"]))
    rows = [(PACKAGE_LABEL[p], a, LIST_PRICE_CHF_MONTH[p]) for p, a in lines() if (p, a) not in taken]
    return pd.DataFrame(rows, columns=["package", "asset", "list_price_chf_month"])


def show(value, suppressed: bool = False) -> str:
    """Display value for k-anonymised cells."""
    if suppressed or value is None or (isinstance(value, float) and pd.isna(value)) or value is pd.NA:
        return f"<{K_ANONYMITY_MIN}"
    return f"{int(value):,}".replace(",", "'")
