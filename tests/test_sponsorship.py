"""Sponsor contracts, impressions, engagement and the access rule (gold tables behind the Sponsor Portal)."""

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from b4l import generator, schemas
from b4l import pricing_rules as pr
from b4l import sponsorship as sp

SEED = 20261123
AS_OF = date(2026, 11, 23)
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def data():
    bronze, world, _ = generator.generate(SEED, AS_OF)
    v = sp.visits(bronze["bookings"], bronze["booking_participants"], bronze["check_ins"], world.calendar,
                  "player_id")
    contracts = sp.gold_contracts(bronze["sponsors"], bronze["sponsor_contracts"], AS_OF)
    acts = bronze["sponsor_activations"].rename(columns={"player_id": "player_key"})
    return {
        "bronze": bronze, "world": world, "v": v, "contracts": contracts, "acts": acts,
        "delivery": sp.delivery_monthly(contracts, v, AS_OF, world.window_start),
        "engagement": sp.engagement_monthly(contracts, acts),
    }


def _visits(rows):
    return pd.DataFrame(rows, columns=["booking_id", "court_id", "hall_zone", "time_band", "player_key", "persons"])


def test_reach_weights_court_and_hall_for_a_show_court():
    v = _visits([
        ("B1", "Court_01", pr.MAIN_HALL, "evening", "p1", 4),
        ("B1", "Court_01", pr.MAIN_HALL, "evening", "p2", 4),
        ("B2", "Court_05", pr.MAIN_HALL, "lunch", "p3", 2),
        ("B3", "Court_09", "West Hall", "lunch", "p4", 2),
    ])
    impressions, main, players = sp.reach(v, sp.SHOW_COURT, "Court_01")
    assert (impressions, main, players) == (3 * 2 + 1 * 3, 2, 3)
    assert sp.reach(v, sp.BANNERS, pr.MAIN_HALL) == (2 * 3, 3, 3)
    assert sp.reach(v, sp.LUNCH_LEAGUE, sp.LEAGUE_ASSET) == (5 * 2, 2, 2)


def test_bar_counts_people_checked_in_once_per_booking():
    v = _visits([("B1", "Court_01", pr.MAIN_HALL, "evening", "p1", 4),
                 ("B1", "Court_01", pr.MAIN_HALL, "evening", "p2", 4),
                 ("B2", "Court_09", "West Hall", "lunch", "p3", 2)])
    assert sp.reach(v, sp.BAR_SHOP, sp.BAR_ASSET) == (1.5 * 6, 6, 3)


def test_every_asset_has_a_package_price_and_impression_model():
    assert set(sp.ASSETS) == set(sp.PACKAGES) == set(sp.LIST_PRICE_CHF_MONTH) == set(sp.IMPRESSION_COMPONENTS)
    for package, components in sp.IMPRESSION_COMPONENTS.items():
        assert all(c in sp.CONTACT_LABEL and w > 0 for c, w in components), package
    assert all(a in pr.SHOW_COURTS for a in sp.ASSETS[sp.SHOW_COURT])
    assert 0 in sp.TERM_DISCOUNT.values()


def test_contracts_dates_status_and_renewal(data):
    c = data["contracts"].set_index("contract_id")
    assert list(c.index) == [x[0] for x in sp.CONTRACTS]
    assert (c["end_date"] > c["start_date"]).all()
    assert (c["start_date"].map(lambda d: d.day) == 1).all()
    assert (c["status"] == "active").all()
    assert (c["contract_value_chf"] == c["price_chf_month"] * c["months"]).all()
    due = c.index[c["renewal_due"]].tolist()
    assert due and all(0 <= c.loc[i, "days_to_end"] <= sp.RENEWAL_WINDOW_DAYS for i in due)
    for cid, _, package, asset, _, months, *_ in sp.CONTRACTS:
        assert c.loc[cid, "months"] == months
        assert asset in sp.ASSETS[package]


def test_promised_impressions_follow_the_media_kit_estimate(data):
    w = data["world"]
    bc = data["bronze"]["sponsor_contracts"].set_index("contract_id")
    for cid, _, package, asset, _, _, _, promise, _ in sp.CONTRACTS:
        est = sp.media_kit_estimate(data["v"], package, asset, w.window_start, AS_OF - timedelta(days=1))
        assert bc.loc[cid, "promised_impressions_month"] == round(est * promise, -2) > 0


def test_activations_are_inside_contract_and_history(data):
    a, c = data["acts"], data["contracts"].set_index("contract_id")
    assert a["activation_id"].is_unique
    assert set(a["activation_type"]) <= set(sp.ACTIVATION_TYPES)
    day = pd.to_datetime(a["activation_ts"]).dt.date
    assert (day >= a["contract_id"].map(c["start_date"])).all()
    assert (day <= a["contract_id"].map(c["end_date"])).all()
    assert (day < AS_OF).all()
    ev = a[a["activation_type"] == sp.EVENT_DAY]
    assert len(ev) >= 2 and ev["player_key"].isna().all() and (day[ev.index].map(date.weekday) == 5).all()
    promo = a[a["activation_type"] == sp.PROMO]
    assert promo["amount_chf"].gt(0).all()
    assert a.loc[a["activation_type"] != sp.PROMO, "amount_chf"].isna().all()
    league = a[a["activation_type"] == sp.LEAGUE_MATCH]
    assert (league.groupby("activation_ref").size() == 4).all()


def test_delivery_pacing_is_consistent(data):
    d = data["delivery"]
    c = data["contracts"].set_index("contract_id")
    for cid, g in d.groupby("contract_id"):
        g = g.sort_values("month")
        assert g["cum_impressions_promised"].is_monotonic_increasing
        assert abs(g["cum_impressions_promised"].iloc[-1] - g["impressions_promised"].sum()) <= len(g)
        full = g[~g["is_partial_month"]]
        assert (full["impressions_promised"] == round(c.loc[cid, "promised_impressions_month"])).all()
    nov = d[d["month"] == date(2026, 11, 1)]
    assert nov["is_partial_month"].all() and (nov["days_covered"] == 22).all()
    assert not d["suppressed"].any()


def test_demo_story_has_an_under_delivering_contract_due_for_renewal(data):
    last = data["delivery"].sort_values("month").groupby("contract_id").last()
    pace = last["cum_impressions_delivered"] / last["cum_impressions_promised"]
    c = data["contracts"].set_index("contract_id")
    behind = pace[pace < 0.95].index
    assert any(c.loc[i, "renewal_due"] for i in behind)
    assert (pace >= 1).sum() >= 3


def test_engagement_suppresses_small_cells(data):
    e = data["engagement"]
    shown = e[~e["suppressed"]]
    people = shown["unique_players"].where(shown["activation_type"] != sp.EVENT_DAY, shown["participants"])
    assert (people.astype(int) >= schemas.K_ANONYMITY_MIN).all()
    hidden = e[e["suppressed"]]
    assert hidden[["activations", "participants", "unique_players", "amount_chf"]].isna().all().all()
    assert set(shown["activation_type"]) == set(sp.ACTIVATION_TYPES)
    league = shown[shown["activation_type"] == sp.LEAGUE_MATCH]
    assert (league["participants"] == 4 * league["activations"]).all()


def test_gold_frames_match_their_schemas(data):
    assert schemas.column_names(schemas.SPONSOR_GOLD["sponsor_contracts"]) == sp.GOLD_CONTRACT_COLUMNS
    assert schemas.column_names(schemas.SPONSOR_GOLD["sponsor_delivery_monthly"]) == sp.DELIVERY_COLUMNS
    assert schemas.column_names(schemas.SPONSOR_GOLD["sponsor_engagement_monthly"]) == sp.ENGAGEMENT_COLUMNS
    assert schemas.column_names(schemas.SPONSOR_GOLD["sponsor_access"]) == sp.ACCESS_COLUMNS
    assert set(sp.FILTERED_TABLES) == set(schemas.SPONSOR_GOLD) - {"sponsor_access"}
    assert schemas.column_names(schemas.BRONZE["sponsor_contracts"]) == sp.CONTRACT_COLUMNS
    assert set(schemas.SPONSOR_GOLD).isdisjoint(schemas.GOLD)


def test_access_rows_and_rule_sql():
    rows = sp.access_rows("demo@example.com", "SP001", "sp-client-id")
    assert rows.values.tolist()[0][:2] == ["demo@example.com", "SP001"]
    assert rows.values.tolist()[1][:2] == ["sp-client-id", sp.ALL_SPONSORS]
    assert len(sp.access_rows("demo@example.com", "SP001", None)) == 1
    fn = sp.visible_fn_sql("cat", "b4l")
    assert "`cat`.`b4l_gold`.sponsor_access" in fn and f"'{sp.ALL_SPONSORS}'" in fn
    assert "current_user()" in sp.row_filter_fn_sql("cat", "b4l")
    with pytest.raises(ValueError):
        sp.visible_fn_sql("cat; DROP", "b4l")


def test_job_and_sponsor_app_wiring():
    job = (ROOT / "resources/b4l_demo_job.job.yml").read_text()
    assert "07_setup_sponsors.py" in job and "sponsor_app_name" in job
    app = (ROOT / "resources/sponsor_portal_app.app.yml").read_text()
    assert "user_api_scopes:" in app and "- sql" in app
