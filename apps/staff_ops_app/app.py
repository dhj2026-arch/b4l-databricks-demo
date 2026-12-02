"""B4L Reception & Ops Cockpit: reads the gold tables and UC functions; writes decisions and the action log to Lakebase only."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import agent_tools as at
import domain as d
import guide
import sponsor_rules as sr
import ui
from data import Settings, make_backend, occupancy, pricing_headline, underfilled_slots
from day_outlook import CONDITION_ICON, HINT_SEPARATOR
from genie_client import SAMPLE_QUESTIONS, GenieClient
from ops_store import DECIDABLE, LOG_LIMIT, DecisionError, make_ops_store, short_uuid, slot_time

ui.setup("B4L Reception & Ops Cockpit")

SETTINGS = Settings()


@st.cache_resource(show_spinner=False)
def get_backend():
    return make_backend(SETTINGS)


@st.cache_data(ttl=300, show_spinner=False)
def load(_backend, backend_name: str, method: str, *args):
    return getattr(_backend, method)(*args)


@st.cache_resource(show_spinner=False)
def get_genie(_backend, backend_name: str) -> GenieClient:
    return GenieClient(_backend.w, SETTINGS.genie_space_title, SETTINGS.genie_space_id)


@st.cache_resource(show_spinner=False)
def get_ops_store(_backend, backend_name: str):
    return make_ops_store(_backend, SETTINGS.lakebase_endpoint, SETTINGS.lakebase_database, SETTINGS.ops_schema)


def current_actor() -> str:
    """The signed-in user's email (set by the Databricks Apps proxy), else a local placeholder."""
    return st.context.headers.get("X-Forwarded-Email") or "local-user (no sign-in header)"


def fetch(method: str, *args) -> pd.DataFrame | None:
    try:
        return load(backend, backend.name, method, *args)
    except Exception as e:  # noqa: BLE001
        st.error(f"Could not load data ({method}): {e}")
        return None


def chf(x: float) -> str:
    return f"CHF {x:,.0f}".replace(",", "'")


def how_to_read(text: str) -> None:
    with st.expander(guide.EXPANDER_LABEL):
        st.markdown(text)


def show_day_outlook(day: date) -> None:
    """Weather, holidays, Aréna events and the demand hint for one day (UC function get_day_context)."""
    ctx = fetch("day_context", day, 1)
    if ctx is None or ctx.empty:
        st.caption("Day outlook: no weather or calendar data for this day.")
        return
    r = ctx.iloc[0]
    with st.container(border=True):
        c = st.columns([1.4, 1, 1, 1])
        if isinstance(r["condition"], str):
            label = "Forecast" if r["is_forecast"] else "Weather"
            c[0].markdown(f"{CONDITION_ICON.get(r['condition'], '')} **{label}: {r['condition']}** · "
                          f"{r['temp_mean_c']:.0f} °C (max {r['temp_max_c']:.0f}) · {r['precip_mm']:.1f} mm")
        else:
            c[0].markdown("**Weather:** not available")
        c[1].markdown(f"🎉 **{r['public_holiday']}**" if isinstance(r["public_holiday"], str) else "No public holiday")
        c[2].markdown(f"🏫 **{r['school_holiday']}**" if isinstance(r["school_holiday"], str) else "School term")
        c[3].markdown("🏟️ **Aréna event tonight**" if r["arena_event"] else "No Aréna event")
        hours = f"Open {r['opening_hours']}" if isinstance(r["opening_hours"], str) else "Closed"
        hints = str(r["demand_hint"]).split(HINT_SEPARATOR)
        st.caption(f"**Day outlook · {hours}**  \n" + "  \n".join(f"• {h}" for h in hints))


backend, backend_reason = get_backend()
try:
    AS_OF = backend.as_of_date()
    LO, HI = backend.date_bounds()
except Exception as e:  # noqa: BLE001
    st.error(f"Cannot reach the gold tables: {e}")
    st.stop()
ops, ops_reason = get_ops_store(backend, backend.name)

# ---------------------------------------------------------------- sidebar
stale_days = (date.today() - AS_OF).days
with st.sidebar:
    ui.sidebar_brand("B4L Fondation", "Ch. du Viaduc 12, 1008 Prilly · 16 courts")
    ui.sidebar_date("As-of date (snapshot)", AS_OF.strftime("%a %d %b %Y"),
                    f"History {LO:%d %b} → {AS_OF - timedelta(days=1):%d %b} · "
                    f"bookings so far until {HI:%d %b}")
    if stale_days > 0:
        st.warning(
            f"Snapshot is {stale_days} day{'s' if stale_days > 1 else ''} old: days from {AS_OF:%d %b} still "
            "count as upcoming. Re-run `b4l_demo_job` before a demo."
        )
    if st.button("↻ Refresh data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    st.divider()
    if backend.name == "live":
        ui.sidebar_status(f"Data: **live** · {backend_reason}")
        st.caption(f"`{SETTINGS.catalog}.{SETTINGS.schema_prefix}_gold`")
    else:
        ui.sidebar_status(f"Data: **mock** · {backend_reason}", ok=False)
    if ops.name == "live":
        ui.sidebar_status(f"Decisions: **Lakebase** · {ops_reason} · {SETTINGS.ops_schema}")
    else:
        ui.sidebar_status(f"Decisions: **in-memory mock** ({ops_reason}); lost when the app restarts.", ok=False)
    with st.expander("ℹ️ About the snapshot"):
        st.markdown(guide.SNAPSHOT)

ui.header(
    "Reception & Ops Cockpit",
    "B4L Fondation · Smart Badminton Center, Prilly · Cockpit accueil et exploitation",
    [(f"Snapshot {AS_OF:%a %d %b %Y}", "warn" if stale_days > 0 else ""),
     ("Live data" if backend.name == "live" else "Mock data", "ok" if backend.name == "live" else "warn"),
     ("Decisions in Lakebase" if ops.name == "live" else "Decisions in memory", "ok" if ops.name == "live" else "warn")],
)

tab_heat, tab_slots, tab_pricing, tab_players, tab_sponsors, tab_genie = st.tabs(
    ["🗓️ Court heatmap", "💶 Slots & prices", "📈 Pricing impact", "👥 Players", "🤝 Sponsors", "💬 Ask Genie"]
)

# ---------------------------------------------------------------- heatmap
with tab_heat:
    how_to_read(guide.HEATMAP)
    c1, c2, _ = st.columns([1, 1, 2])
    day = c1.date_input("Day (jour)", value=min(max(AS_OF, LO), HI), min_value=LO, max_value=HI, key="heat_day")
    hall_choice = c2.selectbox("Hall (salle)", ["All halls", *d.HALLS], key="heat_hall")
    hall = None if hall_choice == "All halls" else hall_choice
    dtype = d.day_type(day)
    show_day_outlook(day)

    kpis = fetch("daily_kpis", day - timedelta(days=7), day)
    if dtype == "closed":
        st.info(f"The centre is closed on {day:%A %d %B %Y}.")
    else:
        future = day >= AS_OF
        if future:
            st.caption("📅 Upcoming day: figures show the bookings made so far (réservations à ce jour).")
        if kpis is not None and not kpis.empty:
            today_k = kpis[kpis["date"] == day]
            prev_k = kpis[kpis["date"] == day - timedelta(days=7)]
            if not today_k.empty:
                k = today_k.iloc[0]
                p = prev_k.iloc[0] if not prev_k.empty and not future else None

                def delta(col, fmt="{:+.0f}"):
                    return None if p is None else fmt.format(k[col] - p[col])

                m = st.columns(5)
                m[0].metric(
                    "Occupancy", f"{k['occupancy_rate']:.0%}",
                    None if p is None else f"{(k['occupancy_rate'] - p['occupancy_rate']) * 100:+.1f} pts",
                    help="Taux d'occupation: booked + blocked minutes / rentable minutes",
                )
                m[1].metric("Revenue", chf(k["revenue_chf"]), delta("revenue_chf", "{:+,.0f}"),
                            help="Chiffre d'affaires from court rental")
                m[2].metric("Bookings", int(k["bookings"]), delta("bookings"), help="Réservations")
                m[3].metric("Check-ins", int(k["check_in_persons"]), delta("check_in_persons"),
                            help="Fréquentation: people checked in at reception")
                m[4].metric("Waitlist", int(k["waitlist_requests"]), delta("waitlist_requests"),
                            help="Liste d'attente: requests for this day")
                if p is not None:
                    st.caption("Deltas vs the same weekday one week earlier.")

        hourly = fetch("court_utilization", day, hall)
        if hourly is not None and not hourly.empty:
            hours = d.heatmap_hours(dtype)
            courts = sorted(hourly["court_id"].unique())
            idx = pd.MultiIndex.from_product([courts, hours], names=["court_id", "hour"])
            grid = hourly.set_index(["court_id", "hour"]).reindex(idx)
            occ = grid["occupancy_rate"].unstack("hour") * 100
            tier = grid["tier"].unstack("hour")
            booked = grid["booked_minutes"].unstack("hour")
            blocked = grid["blocked_minutes"].unstack("hour")
            avail = grid["available_minutes"].unstack("hour")
            revenue = grid["revenue_chf"].unstack("hour")
            price = tier.apply(lambda col: col.map(lambda t: d.TIER_PRICE_CHF.get(t)))
            label = tier.apply(lambda col: col.map(lambda t: d.tier_label(t) if isinstance(t, str) else ""))
            custom = np.dstack([f.to_numpy(dtype=object) for f in (label, price, booked, blocked, avail, revenue)])
            text = blocked.apply(lambda col: col.map(lambda b: "⛔" if b and b > 0 else ""))
            x_labels = [f"{h:02d}:00" for h in hours]
            y_labels = [f"{c} {'★' if c in d.SHOW_COURTS else ''}".strip() for c in courts]
            fig = go.Figure(
                go.Heatmap(
                    z=occ.to_numpy(), x=x_labels, y=y_labels, customdata=custom, text=text.to_numpy(),
                    texttemplate="%{text}", zmin=0, zmax=100, colorscale=ui.SEQUENTIAL,
                    colorbar={"title": "Occupancy %", "thickness": 12}, xgap=3, ygap=3,
                    hovertemplate=(
                        "<b>%{y} · %{x}</b><br>Tier: %{customdata[0]}<br>Base price: CHF %{customdata[1]:.0f}"
                        "<br>Occupancy: %{z:.0f}%<br>Booked: %{customdata[2]:.0f} min · "
                        "Blocked: %{customdata[3]:.0f} min / %{customdata[4]:.0f}"
                        "<br>Revenue: CHF %{customdata[5]:.0f}<extra></extra>"
                    ),
                )
            )
            fig.update_yaxes(autorange="reversed", showgrid=False)
            fig.update_xaxes(showgrid=False, side="top")
            fig.update_layout(height=560, margin={"l": 10, "r": 10, "t": 50, "b": 10},
                              title=f"{day:%A %d %B %Y} · {hall_choice} · rentable hours "
                                    f"{d.rentable_window(dtype)[0]:%H:%M}–{d.rentable_window(dtype)[1]:%H:%M}")
            with st.container(border=True):
                st.plotly_chart(fig, use_container_width=True)
            st.caption(
                "⛔ = court block (Bad'matin, private lesson, club BLA or school) · ★ = Prime Show Court · "
                f"Hall occupancy {occupancy(hourly):.0%}. Hover a cell for tier and base price."
            )
            with st.expander("Tariff tiers (tarifs)"):
                st.dataframe(
                    pd.DataFrame(
                        [{"Tier": d.tier_label(t), "Base price CHF / court / hour": d.TIER_PRICE_CHF[t]} for t in d.TIERS]
                    ),
                    hide_index=True,
                )
        elif hourly is not None:
            st.info("No hourly data for this day.")

# ---------------------------------------------------------------- slots & prices
with tab_slots:
    how_to_read(guide.SLOTS)
    first_future = max(AS_OF, LO)
    c1, c2, _ = st.columns([1, 1, 2])
    slot_day = c1.date_input(
        "Upcoming day", value=first_future, min_value=first_future, max_value=HI, key="slot_day"
    )
    threshold = c2.slider(
        "Under-filled if booked share < x · 4-week fill rate", 0.3, 1.0, 0.6, 0.05, key="slot_threshold"
    )
    show_day_outlook(slot_day)
    slots = fetch("slot_features", slot_day)
    if d.day_type(slot_day) == "closed":
        st.info("Closed day.")
    elif slots is not None and not slots.empty:
        s = underfilled_slots(slots, threshold)
        s["start"] = pd.to_datetime(s["slot_start_ts"]).dt.strftime("%H:%M")
        s["tier_label"] = s["tier"].map(d.tier_label)
        n_under = int(s["underfilled"].sum())
        ui.section("Demand for the day", "Bookings so far against the usual fill of the same weekday and time")
        m = st.columns(4)
        m[0].metric("Slots", len(s), help="Créneaux: start times on this day")
        m[1].metric("Under-filled", n_under, help="Candidates for a demand-based price")
        m[2].metric("Courts booked so far", int(s["booked_courts_now"].sum()))
        m[3].metric("Waitlist requests", int(s["waitlist_requests"].fillna(0).sum()))

        fig = go.Figure()
        fig.add_bar(
            x=s["start"], y=s["booked_share"] * 100, name="Booked now (%)",
            marker_color=[ui.ORANGE if u else ui.BLUE for u in s["underfilled"]],
            customdata=s[["tier_label", "base_price_chf", "booked_courts_now", "courts_available"]],
            hovertemplate="%{x} · %{customdata[0]} · CHF %{customdata[1]:.0f}<br>"
                          "%{customdata[2]} / %{customdata[3]} courts booked<extra></extra>",
        )
        fig.add_scatter(
            x=s["start"], y=s["hist_fill_rate_4w"] * 100, name="Fill rate, last 4 weeks (%)",
            mode="lines+markers", line={"color": ui.NAVY, "dash": "dot"},
        )
        fig.update_layout(
            height=360, margin={"l": 10, "r": 10, "t": 60, "b": 10}, yaxis_title="%", yaxis_range=[0, 105],
            legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 1, "xanchor": "right"},
            title=f"{slot_day:%A %d %B %Y} · orange = under-filled", bargap=0.25,
        )
        with st.container(border=True):
            st.plotly_chart(fig, use_container_width=True)

        table = s[[
            "start", "tier_label", "base_price_chf", "courts_available", "booked_courts_now", "booked_share",
            "hist_fill_rate_4w", "gap_vs_hist", "waitlist_requests", "underfilled",
        ]]
        try:
            styled = table.style.apply(
                lambda row: ["background-color: #FFECE7" if row["underfilled"] else "" for _ in row], axis=1
            )
        except (AttributeError, ImportError):
            styled = table
        st.dataframe(
            styled, hide_index=True, use_container_width=True, height=300,
            column_config={
                "start": "Start",
                "tier_label": "Tier (tarif)",
                "base_price_chf": st.column_config.NumberColumn("Base price", format="CHF %.0f"),
                "courts_available": "Courts available",
                "booked_courts_now": "Booked now",
                "booked_share": st.column_config.ProgressColumn("Booked share", min_value=0, max_value=1),
                "hist_fill_rate_4w": st.column_config.ProgressColumn("Fill rate 4w", min_value=0, max_value=1),
                "gap_vs_hist": st.column_config.NumberColumn("Gap vs history", format="%.2f"),
                "waitlist_requests": "Waitlist",
                "underfilled": st.column_config.CheckboxColumn("Dynamic-pricing candidate"),
            },
        )
        st.caption(
            "Under-filled slots are candidates for demand-based pricing (CHF 18–42, max ±40% from the tier). "
            "Slots further ahead naturally have fewer bookings so far; pass holders are never re-priced."
        )
    elif slots is not None:
        st.info("No slot features for this day.")

    ui.section("Bookings at risk of late cancellation",
               "Annulations tardives (< 24 h) and no-shows predicted by the cancellation model")
    risk = fetch("cancellation_risk", slot_day)
    if risk is not None and risk.empty:
        st.info("No scored bookings for this day: scores cover upcoming bookings (run `b4l_demo_job`).")
    elif risk is not None:
        high = risk["risk_band"] == "high"
        m = st.columns(3)
        m[0].metric("Bookings scored", len(risk))
        m[1].metric("High risk", int(high.sum()), help="Late-cancellation probability of 15% or more")
        m[2].metric("High risk with a waitlist", int((high & (risk["open_waitlist_matches"] > 0)).sum()),
                    help="Someone on the waitlist could take the court if it is cancelled")
        show_all = st.toggle("Show low-risk bookings too", key=f"risk_all_{slot_day}")
        view = (risk if show_all else risk[risk["risk_band"] != "low"]).copy()
        if view.empty:
            st.caption("No medium- or high-risk bookings on this day.")
        else:
            view["start"] = pd.to_datetime(view["start_ts"]).dt.strftime("%H:%M")
            view["booker"] = view["booker_uuid"].map(short_uuid)
            prior = view["booker_prior_bookings"].fillna(0).astype(int)
            late = (view["booker_prior_late_rate"].fillna(0) * prior).round().astype(int)
            view["history"] = [f"{a} of {b} late" if b else "first booking" for a, b in zip(late, prior)]
            view["late_cancel_probability"] = view["late_cancel_probability"] * 100
            st.dataframe(
                view[["start", "court_id", "booking_id", "booker", "party_size", "late_cancel_probability",
                      "risk_band", "history", "open_waitlist_matches", "suggested_action"]],
                hide_index=True, use_container_width=True, height=min(420, 40 + 35 * len(view)),
                column_config={
                    "start": "Start", "court_id": "Court", "booking_id": "Booking", "booker": "Booker",
                    "party_size": "Players",
                    "late_cancel_probability": st.column_config.ProgressColumn(
                        "Late-cancellation risk", min_value=0, max_value=100, format="%.0f%%"),
                    "risk_band": "Risk", "history": "Booker's past bookings",
                    "open_waitlist_matches": "Waitlist", "suggested_action": "Suggested action",
                },
            )
        st.caption("A nudge, not a penalty: confirm with the booker the day before. If the court is freed, "
                   "Players → Concierge messages → Waitlist backfill drafts the offer for the next player.")

    ui.section("Price decisions · one court at a time",
               "Pick a start time, review the AI price per court, then approve it or override within the guardrails")
    flash = st.session_state.pop("decision_flash", None)
    if flash:
        st.success(flash)
    try:
        summary = ops.slot_summary(slot_day)
    except Exception as e:  # noqa: BLE001
        st.error(f"Cannot reach Lakebase: {e}")
        summary = None
    if summary is not None and summary.empty:
        st.info("No AI prices for this day yet: recommendations cover the next 7 days (run `b4l_demo_job`).")
    elif summary is not None:
        def summary_label(i: int) -> str:
            r = summary.iloc[i]
            return (f"{slot_time(r['slot_key'])[-5:]} · {r['tier']} · CHF {r['base_price_chf']:.0f} → "
                    f"{r['recommended_price_chf']:.0f} · {r['proposed']} open, "
                    f"{r['approved'] + r['overridden']} decided")

        changed = summary.index[summary["recommended_price_chf"] != summary["base_price_chf"]]
        pick = st.selectbox("Start time (AI price shown after the arrow)", range(len(summary)),
                            index=int(changed[0]) if len(changed) else 0, format_func=summary_label,
                            key=f"decision_slot_{slot_day}")
        slot = summary.iloc[pick]
        st.info(f"**Why this price:** {slot['reason']}", icon="💡")
        courts = ops.court_slots(slot["slot_key"])
        left, right = st.columns([3, 2], gap="medium")
        with left:
            st.dataframe(
                courts[["court_id", "hall_zone", "status", "dynamic_price_chf", "recommended_price_chf",
                        "decided_by", "decided_at", "decision_reason"]],
                hide_index=True, use_container_width=True, height=420,
                column_config={
                    "court_id": "Court", "hall_zone": "Hall", "status": "Status",
                    "dynamic_price_chf": st.column_config.NumberColumn("Live price", format="CHF %.0f"),
                    "recommended_price_chf": st.column_config.NumberColumn("AI price", format="CHF %.0f"),
                    "decided_by": "Decided by",
                    "decided_at": st.column_config.DatetimeColumn("Decided at", format="DD.MM HH:mm"),
                    "decision_reason": "Reason",
                },
            )
        open_courts = courts[courts["status"].isin(DECIDABLE)]
        with right:
            if open_courts.empty:
                st.info("No open court at this time: booked and blocked courts keep their price.")
            else:
                with st.container(border=True):
                    court = st.selectbox(
                        "Court", open_courts["slot_id"].tolist(), key=f"decision_court_{slot['slot_key']}",
                        format_func=lambda sid: (lambda r: f"{r['court_id']} · {r['status']} · live CHF "
                                                           f"{r['dynamic_price_chf']:.0f}")(
                            open_courts.set_index("slot_id").loc[sid]),
                    )
                    row = open_courts.set_index("slot_id").loc[court]
                    lo, hi = d.price_bounds(row["tier"])
                    actor = current_actor()
                    st.markdown(f"**Approve the AI price** · CHF {row['recommended_price_chf']:.0f}")
                    if st.button(f"✅ Approve CHF {row['recommended_price_chf']:.0f} for {row['court_id']}",
                                 key="approve_btn", type="primary", use_container_width=True):
                        try:
                            r = ops.approve(court, actor)
                            st.session_state["decision_flash"] = (
                                f"Approved CHF {r['dynamic_price_chf']:.0f} on {r['court_id']} at "
                                f"{slot_time(r['slot_key'])}.")
                            st.rerun()
                        except DecisionError as e:
                            st.error(str(e))
                    with st.form("override_form", clear_on_submit=True, border=False):
                        st.markdown(f"**Or override** · CHF {lo:.0f}–{hi:.0f} for {d.tier_label(row['tier'])}")
                        price = st.number_input("Price (CHF)", min_value=lo, max_value=hi, step=1.0,
                                                value=float(min(max(row["recommended_price_chf"], lo), hi)))
                        reason = st.text_input("Reason (required)", placeholder="e.g. Club tournament warm-up")
                        if st.form_submit_button(f"✏️ Override {row['court_id']}", use_container_width=True):
                            try:
                                g = backend.guardrail(court, float(price))
                                if g is None:
                                    raise DecisionError(f"No slot features for {slot_time(row['slot_key'])}.")
                                if g["applied_rule"] != "within_bounds" or g["final_price_chf"] != price:
                                    raise DecisionError(
                                        f"Guardrails: {g['reason']} (CHF {g['final_price_chf']:.0f}).")
                                r = ops.override(court, price, reason, actor)
                                st.session_state["decision_flash"] = (
                                    f"Override CHF {r['dynamic_price_chf']:.0f} on {r['court_id']} at "
                                    f"{slot_time(r['slot_key'])} · guardrails: {g['reason'].lower()}.")
                                st.rerun()
                            except DecisionError as e:
                                st.error(str(e))
                    st.caption(f"Signed in as {actor}. Overrides are checked with "
                               "`apply_dynamic_price_with_guardrails` first; every decision is logged below.")

    ui.section(f"Action log · latest {LOG_LIMIT}", "Price decisions, concierge messages and lobbies, newest first")
    try:
        log = ops.action_log(LOG_LIMIT)
    except Exception as e:  # noqa: BLE001
        st.error(f"Cannot read the action log: {e}")
        log = None
    if log is not None and log.empty:
        st.caption("No decisions or concierge actions yet.")
    elif log is not None:
        st.dataframe(
            log.assign(slot_key=log["slot_key"].map(lambda k: slot_time(k) if isinstance(k, str) else None)),
            hide_index=True, use_container_width=True, height=320,
            column_config={
                "ts": st.column_config.DatetimeColumn("When (UTC)", format="DD.MM HH:mm:ss"),
                "actor": "Who", "action_type": "Action", "status": "Status", "summary": "What", "court_id": "Court",
                "slot_key": "Slot",
                "old_price_chf": st.column_config.NumberColumn("Old", format="CHF %.0f"),
                "new_price_chf": st.column_config.NumberColumn("New", format="CHF %.0f"),
                "recommended_price_chf": st.column_config.NumberColumn("AI price", format="CHF %.0f"),
                "reason": "Reason",
            },
        )

# ---------------------------------------------------------------- pricing impact
SCENARIOS = {"low": "Low sensitivity", "mid": "Mid sensitivity", "high": "High sensitivity"}

with tab_pricing:
    how_to_read(guide.PRICING)
    st.info(
        "Simulated backtest: the result depends on how price-sensitive players are, which is an assumption. "
        "Read it as a range and confirm it with a pilot before changing the tariff."
    )
    bt = fetch("pricing_backtest")
    if bt is not None and bt.empty:
        st.info("No backtest yet: run the `backtest` task of `b4l_demo_job`.")
    elif bt is not None:
        head = pricing_headline(bt).set_index("elasticity_scenario")
        order = [s for s in SCENARIOS if s in head.index]
        rev = head.loc[order, "revenue_change_per_week_chf"]
        pct = head.loc[order, "revenue_change_pct"]
        occ = head.loc[order, "offpeak_occupancy_change_pts"]
        ui.section("Static tariff vs dynamic prices", "Replay of the last 24 weeks with the recommended prices")
        m = st.columns(3)
        m[0].metric("Revenue change per week", f"{chf(rev.min())} to {chf(rev.max())}",
                    f"{pct.min():+.1%} to {pct.max():+.1%}", delta_color="off")
        m[1].metric("Off-peak occupancy (Day + Lunch)", f"{occ.min():+.1f} to {occ.max():+.1f} pts", delta_color="off")
        m[2].metric("Slots re-priced", f"{head['share_slots_repriced'].iloc[0]:.0%}")
        st.caption(
            f"Range over low, mid and high price sensitivity · 24 weeks of history · static revenue "
            f"{chf(head['static_revenue_per_week_chf'].iloc[0])} per week."
        )

        scenario = st.radio("Price sensitivity (sensibilité au prix)", order, index=order.index("mid") if "mid" in order else 0,
                            format_func=SCENARIOS.get, horizontal=True, key="pricing_scenario")
        g = bt[bt["elasticity_scenario"] == scenario]
        by_tier = g.groupby("tier")[["static_revenue_chf", "dynamic_revenue_chf"]].sum().reindex(d.TIERS)
        change = by_tier["dynamic_revenue_chf"] - by_tier["static_revenue_chf"]
        labels = [d.tier_label(t) for t in by_tier.index]
        fig = go.Figure()
        fig.add_bar(x=labels, y=by_tier["static_revenue_chf"], name="Tariff (static)", marker_color=ui.LIGHT)
        fig.add_bar(x=labels, y=by_tier["dynamic_revenue_chf"], name="Dynamic prices", marker_color=ui.BLUE,
                    text=[f"{c:+,.0f}".replace(",", "'") for c in change], textposition="outside")
        fig.update_layout(barmode="group", height=360, margin={"l": 10, "r": 10, "t": 40, "b": 10},
                          yaxis_title="CHF over 24 weeks",
                          legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 1, "xanchor": "right"},
                          title=f"Revenue by tier · {SCENARIOS[scenario].lower()} · labels = change in CHF")
        with st.container(border=True):
            st.plotly_chart(fig, use_container_width=True)

        c1, c2 = st.columns(2)
        weeks = sorted(g["week_start"].unique())
        x = [f"{w:%d %b}" for w in weeks]
        for col, field, title in ((c1, "static_occupancy", "Occupancy at the tariff"),
                                  (c2, "dynamic_occupancy", "Occupancy with dynamic prices")):
            z = g.pivot(index="tier", columns="week_start", values=field).reindex(index=list(d.TIERS), columns=weeks)
            hm = go.Figure(go.Heatmap(z=z.to_numpy() * 100, x=x, y=labels, zmin=0, zmax=100, colorscale=ui.SEQUENTIAL,
                                      colorbar={"title": "%", "thickness": 12}, xgap=2, ygap=2,
                                      hovertemplate="%{y} · week of %{x}<br>Occupancy %{z:.0f}%<extra></extra>"))
            hm.update_layout(height=300, margin={"l": 10, "r": 10, "t": 40, "b": 10}, title=title)
            with col.container(border=True):
                st.plotly_chart(hm, use_container_width=True)

    ui.section("One slot: why this price?", "Expected courts booked and revenue at each candidate price")
    curve_slots = fetch("demand_curve_slots")
    if curve_slots is not None and not curve_slots.empty:
        def slot_label(i: int) -> str:
            r = curve_slots.iloc[i]
            name = f"{r['demo_label']} · " if isinstance(r["demo_label"], str) else ""
            return f"{name}{pd.Timestamp(r['slot_start_ts']):%a %d %b %H:%M} · {r['tier']} · " \
                   f"CHF {r['base_price_chf']:.0f} → {r['recommended_price_chf']:.0f}"

        pick = st.selectbox("Upcoming slot", range(len(curve_slots)), format_func=slot_label, key="curve_slot")
        curve = fetch("demand_curve", curve_slots.iloc[pick]["slot_key"])
        if curve is not None and not curve.empty:
            tariff = curve[curve["is_tariff"]]
            rec = curve[curve["is_recommended"]]
            fig = go.Figure()
            fig.add_bar(x=curve["candidate_price_chf"], y=curve["expected_courts_booked"], name="Expected courts booked",
                        marker_color=ui.LIGHT, yaxis="y2", hovertemplate="CHF %{x:.0f}: %{y:.1f} courts<extra></extra>")
            fig.add_scatter(x=curve["candidate_price_chf"], y=curve["expected_revenue_chf"], name="Expected revenue",
                            mode="lines+markers", line={"color": ui.BLUE, "width": 3},
                            hovertemplate="CHF %{x:.0f}: CHF %{y:.0f} expected<extra></extra>")
            for frame, name, symbol, color in ((tariff, "Tariff", "diamond", ui.NAVY),
                                               (rec, "Recommended", "star", ui.ORANGE)):
                fig.add_scatter(x=frame["candidate_price_chf"], y=frame["expected_revenue_chf"], name=name,
                                mode="markers", marker={"symbol": symbol, "size": 16, "color": color})
            fig.update_layout(
                height=380, margin={"l": 10, "r": 10, "t": 30, "b": 10}, xaxis_title="Price per court per hour (CHF)",
                yaxis={"title": "Expected slot revenue (CHF)"},
                yaxis2={"title": "Courts", "overlaying": "y", "side": "right", "showgrid": False, "rangemode": "tozero"},
                legend={"orientation": "h", "y": 1.12},
            )
            st.plotly_chart(fig, use_container_width=True)
            r0 = curve.iloc[0]
            if not tariff.empty and not rec.empty:
                t, r = tariff.iloc[0], rec.iloc[0]
                text = (f"{int(r0['booked_courts_now'])} of {int(r0['courts_available'])} courts already booked. "
                        f"At the tariff CHF {t['candidate_price_chf']:.0f}: {t['expected_courts_booked']:.1f} courts, "
                        f"{chf(t['expected_revenue_chf'])}. ")
                if r["is_tariff"]:
                    top = curve.loc[curve["expected_new_revenue_chf"].idxmax()]
                    gain = top["expected_new_revenue_chf"] / max(t["expected_new_revenue_chf"], 1.0) - 1
                    text += (f"The tariff is kept: the best price, CHF {top['candidate_price_chf']:.0f}, adds only "
                             f"{gain:.0%} on the courts still to sell, or the slot is protected by the pricing rules "
                             "(see How to read this).")
                else:
                    text += (f"At CHF {r['candidate_price_chf']:.0f}: {r['expected_courts_booked']:.1f} courts, "
                             f"{chf(r['expected_revenue_chf'])}.")
                st.caption(text)

    ui.section("Upcoming price changes", "Recommended price vs tariff for every upcoming start time")
    recs = fetch("price_recommendations")
    if recs is not None and not recs.empty:
        pc = recs["price_change_pct"].astype(float) * 100
        hist = go.Figure(go.Histogram(x=pc, xbins={"start": -42.5, "end": 42.5, "size": 5}, marker_color=ui.BLUE,
                                      hovertemplate="%{x}%: %{y} slots<extra></extra>"))
        for edge in (-100 * d.MAX_MOVE_PCT, 100 * d.MAX_MOVE_PCT):
            hist.add_vline(x=edge, line={"color": ui.ORANGE, "dash": "dash"}, annotation_text="guardrail")
        hist.update_layout(height=300, margin={"l": 10, "r": 10, "t": 30, "b": 10}, bargap=0.05,
                           xaxis_title="Recommended vs tariff (%)", yaxis_title="Upcoming slots", xaxis_range=[-45, 45])
        st.plotly_chart(hist, use_container_width=True)
        st.caption(
            f"{len(recs)} upcoming slot starts · {int((pc != 0).sum())} with a new price · prices stay within "
            f"CHF {d.PRICE_FLOOR_CHF:.0f}–{d.PRICE_CEILING_CHF:.0f} and ±{d.MAX_MOVE_PCT:.0%} of the tariff."
        )

# ---------------------------------------------------------------- players
with tab_players:
    how_to_read(guide.PLAYERS)
    actor = current_actor()
    flash = st.session_state.pop("players_flash", None)
    if flash:
        st.success(flash)
    sub_watch, sub_concierge, sub_lobby = st.tabs(
        ["⚠️ At-risk & expiring passes", "✉️ Concierge messages", "🏸 Doubles lobby"])
    with sub_watch:
        c1, c2 = st.columns(2)
        with c1:
            ui.section("At-risk regulars", "Risque de départ: usual players whose visits have dropped")
            min_baseline = st.number_input(
                "Regular = usual plays per 30 days ≥", 2.0, 20.0, 2.0, step=0.5, key="min_baseline",
                help="Average over days 31-120 before the snapshot; flagged when the last 30 days fell to ≤ 35% of it.",
            )
            risk = fetch("at_risk_players", float(min_baseline), 200)
            if risk is not None:
                st.metric("Players flagged", len(risk))
                st.dataframe(
                    risk.assign(play_change_pct=pd.to_numeric(risk["play_change_pct"], errors="coerce") * 100),
                    hide_index=True, use_container_width=True, height=420,
                    column_config={
                        "player_uuid": st.column_config.TextColumn("Player (pseudonymised)", width="medium"),
                        "segment": "Segment", "skill_tier": "Level", "preferred_lang": "Lang",
                        "play_change_pct": st.column_config.NumberColumn("Change", format="%.0f%%"),
                        "avg_monthly_plays_baseline": st.column_config.NumberColumn("Usual / 30 d", format="%.1f"),
                        "plays_prev_30d": "Prev 30 d",
                        "plays_last_30d": "Last 30 d",
                        "days_since_last_play": "Days since last play",
                    },
                )
        with c2:
            ui.section("Pass Chrono expiring ≤ 14 days", "Unused hours that are about to be lost")
            chrono = fetch("expiring_chrono", 14)
            if chrono is not None:
                with_hours = chrono[chrono["pass_hours_remaining"].fillna(0) > 0]
                st.metric("Passes with unused hours", len(with_hours), f"{int(with_hours['pass_hours_remaining'].sum())} h left")
                st.dataframe(
                    chrono, hide_index=True, use_container_width=True, height=420,
                    column_config={
                        "player_uuid": st.column_config.TextColumn("Player (pseudonymised)", width="medium"),
                        "segment": "Segment", "preferred_lang": "Lang", "pass_product": "Pass",
                        "pass_hours_remaining": "Hours left",
                        "pass_expires_at": st.column_config.DatetimeColumn("Expires", format="DD.MM.YYYY"),
                        "days_to_pass_expiry": "Days to expiry",
                    },
                )

    with sub_concierge:
        ui.section("Draft a message, staff approve")
        st.caption("Drafts come from the UC function `trigger_player_concierge` in the player's language. Approving "
                   "logs the message in Lakebase; nothing is sent to the player in this demo.")
        trigger = st.radio("Trigger", at.TRIGGERS, format_func=at.TRIGGER_LABELS.get, horizontal=True,
                           key="concierge_trigger")
        if trigger == at.WAITLIST_BACKFILL:
            wl = fetch("open_waitlist", AS_OF, d.FUTURE_DAYS)
            cands = None if wl is None else wl.drop_duplicates("player_uuid").assign(
                label=lambda f: [f"{short_uuid(u)} · waiting for {pd.Timestamp(t):%a %d %b %H:%M} · party of {n} · {lang}"
                                 for u, t, n, lang in zip(f["player_uuid"], f["window_start_ts"], f["party_size"],
                                                          f["preferred_lang"])])
        elif trigger == at.PASS_EXPIRY:
            ch = fetch("expiring_chrono", at.PASS_REMINDER_DAYS)
            cands = None if ch is None else ch[ch["pass_hours_remaining"].fillna(0) > 0].assign(
                label=lambda f: [f"{short_uuid(u)} · {int(h)} h left · expires in {int(n)} days · {lang}"
                                 for u, h, n, lang in zip(f["player_uuid"], f["pass_hours_remaining"],
                                                          f["days_to_pass_expiry"], f["preferred_lang"])])
        elif trigger == at.RETENTION_VOUCHER:
            rk = fetch("at_risk_players", 2.0, 200)
            cands = None if rk is None else rk.assign(
                label=lambda f: [f"{short_uuid(u)} · {s} · {int(p)} plays last 30 d (usually {b:.1f}) · {lang}"
                                 for u, s, p, b, lang in zip(f["player_uuid"], f["segment"], f["plays_last_30d"],
                                                             f["avg_monthly_plays_baseline"], f["preferred_lang"])])
        else:
            og = fetch("organisers", 300)
            cands = None if og is None else og.assign(
                label=lambda f: [f"{short_uuid(u)} · {t} · {f2} · {lang}" for u, t, f2, lang in zip(
                    f["player_uuid"], f["skill_tier"],
                    [f"{d.DAY_NAMES[int(x) - 1][:3]} {int(h):02d}:00" if pd.notna(x) else "no usual day"
                     for x, h in zip(f["preferred_day_of_week"], f["preferred_hour"])], f["preferred_lang"])])
        if cands is not None and cands.empty:
            st.info("No player matches this trigger right now.")
        elif cands is not None:
            cands = cands.reset_index(drop=True)
            who = st.selectbox(f"Player ({len(cands)} candidates)", range(len(cands)),
                               format_func=lambda i: cands.at[i, "label"], key=f"concierge_player_{trigger}")
            uuid_ = cands.at[who, "player_uuid"]
            try:
                draft = load(backend, backend.name, "concierge", uuid_, trigger)
            except Exception as e:  # noqa: BLE001
                st.error(f"Could not draft the message: {e}")
                draft = None
            if draft is None:
                st.warning("Player not found in the gold features.")
            elif not draft["eligible"]:
                st.info(f"Not eligible: {draft['note']}.")
            else:
                with st.form(f"concierge_form_{trigger}_{uuid_}"):
                    msg = st.text_area(f"Message ({draft['language'].upper()}) · edit before approving if needed",
                                       draft["message"], height=110)
                    if st.form_submit_button("📨 Approve & log (demo: not sent)", type="primary"):
                        try:
                            ops.send_concierge(draft, msg, actor)
                            st.session_state["players_flash"] = (
                                f"Logged a {at.TRIGGER_LABELS[trigger].lower()} message for {short_uuid(uuid_)}.")
                            st.rerun()
                        except DecisionError as e:
                            st.error(str(e))
                        except Exception as e:  # noqa: BLE001
                            st.error(f"Cannot write to Lakebase: {e}")

    with sub_lobby:
        ui.section("Open a doubles lobby")
        st.caption(f"Partners come from the UC function `find_doubles_partners`: same level, active in the last 30 days, "
                   f"usual start hour within {at.PARTNER_HOUR_WINDOW} h. Staff pick an open court (under-filled starts first) "
                   f"and open the lobby: it is saved in Lakebase with {at.LOBBY_SPOTS} spots open, and one invitation per "
                   "person, quoting the court's live price, is logged (not sent in this demo).")
        org = fetch("organisers", 300)
        if org is not None and not org.empty:
            org = org.reset_index(drop=True)
            oi = st.selectbox(
                "Organiser (most active players first)", range(len(org)), key="doubles_organiser",
                format_func=lambda i: (lambda r: f"{short_uuid(r['player_uuid'])} · {r['skill_tier']} · "
                                                 f"{r['plays_last_30d']} plays last 30 d · {r['preferred_lang']}")(org.iloc[i]))
            o = org.iloc[oi]
            partners = fetch("doubles_partners", o["player_uuid"])
            if partners is not None and partners.empty:
                st.info("No active partner at this level and time.")
            elif partners is not None:
                st.dataframe(
                    partners, hide_index=True, use_container_width=True,
                    column_config={
                        "partner_uuid": st.column_config.TextColumn("Partner (pseudonymised)", width="medium"),
                        "skill_tier": "Level", "preferred_day_of_week": "Usual day (1 = Mon)",
                        "preferred_hour": "Usual hour", "plays_last_30d": "Plays last 30 d",
                        "played_together": st.column_config.CheckboxColumn("Played together"),
                        "match_score": "Score", "preferred_lang": "Lang",
                    },
                )
                minutes = st.radio("Game length", at.GAME_MINUTES, index=at.GAME_MINUTES.index(at.DEFAULT_GAME_MINUTES),
                                   format_func=lambda m: at.duration_label(m, True), horizontal=True, key="lobby_minutes")
                try:
                    courts_ahead = ops.court_slots_between(AS_OF, AS_OF + timedelta(days=8))
                except Exception as e:  # noqa: BLE001
                    st.error(f"Cannot reach Lakebase: {e}")
                    courts_ahead = None
                if courts_ahead is not None:
                    days = sorted({date.fromisoformat(k[:10]) for k in courts_ahead["slot_key"]})
                    feats = [f for f in (fetch("slot_features", x) for x in days) if f is not None and not f.empty]
                    feats = underfilled_slots(pd.concat(feats, ignore_index=True)) if feats else pd.DataFrame()
                    options = at.lobby_slot_options(courts_ahead, feats, o["preferred_day_of_week"],
                                                    int(o["preferred_hour"]), minutes)
                    if options.empty:
                        st.info(f"No court open for {at.duration_label(minutes, False)} in the next 7 days within "
                                f"{at.PARTNER_HOUR_WINDOW} h of the organiser's usual hour.")
                if courts_ahead is not None and not options.empty:
                    st.markdown(f"**Game time and court** · courts open for the whole {at.duration_label(minutes, False)}, "
                                f"starting within {at.PARTNER_HOUR_WINDOW} h of the organiser's usual hour "
                                f"({int(o['preferred_hour']):02d}:00) · under-filled starts first")
                    st.dataframe(
                        options.assign(price=[at.price_status(r.best_price_chf, r.tariff_chf, r.ai_price_chf)
                                              for r in options.itertuples()],
                                       booked_share=options["booked_share"].astype(float) * 100,
                                       hist_fill_rate_4w=options["hist_fill_rate_4w"].astype(float) * 100)[[
                            "start", "end", "tier", "underfilled", "usual_day", "open_courts", "discounted_courts",
                            "best_price_chf", "tariff_chf", "price", "booked_share", "hist_fill_rate_4w"]],
                        hide_index=True, use_container_width=True, height=250,
                        column_config={
                            "start": st.column_config.DatetimeColumn("Start", format="ddd DD.MM HH:mm"),
                            "end": st.column_config.DatetimeColumn("End", format="HH:mm"), "tier": "Tier at start",
                            "underfilled": st.column_config.CheckboxColumn("Under-filled"),
                            "usual_day": st.column_config.CheckboxColumn("Organiser's usual day"),
                            "open_courts": "Courts open", "discounted_courts": "With approved discount",
                            "best_price_chf": st.column_config.NumberColumn("Cheapest game", format="CHF %.2f"),
                            "tariff_chf": st.column_config.NumberColumn("At tariff", format="CHF %.2f"),
                            "price": "Price status",
                            "booked_share": st.column_config.NumberColumn("Booked now", format="%.0f%%"),
                            "hist_fill_rate_4w": st.column_config.NumberColumn("Usual fill", format="%.0f%%"),
                        },
                    )
                    si = st.selectbox(
                        "Start time", range(len(options)), key=f"lobby_slot_{o['player_uuid']}_{minutes}",
                        format_func=lambda i: (lambda r: f"{r['start']:%a %d %b %H:%M}–{r['end']:%H:%M} · {r['tier']} · "
                                                         f"{r['open_courts']} courts open · from CHF "
                                                         f"{at.chf_amount(r['best_price_chf'])}"
                                                         + (" · under-filled" if r["underfilled"] else ""))(options.iloc[i]))
                    opt = options.iloc[si]
                    start = opt["start"].to_pydatetime()
                    games = at.court_games(at.court_index(courts_ahead), start, minutes).set_index("court_id")
                    cid = st.selectbox(
                        "Court (cheapest game first)", games.index.tolist(), key=f"lobby_court_{opt['slot_key']}_{minutes}",
                        format_func=lambda c: (lambda g: f"{c} · {g['hall_zone']} · CHF {at.chf_amount(g['price_chf'])} · "
                                                         + at.price_status(g["price_chf"], g["tariff_chf"],
                                                                           g["ai_price_chf"]))(games.loc[c]))
                    game = games.loc[cid]
                    if game["to_approve"]:
                        st.info(f"The AI price for this game on {cid} is CHF {at.chf_amount(game['ai_price_chf'])} "
                                f"(now CHF {at.chf_amount(game['price_chf'])}). Approve it to offer the discount in the "
                                f"invitations: {len(game['to_approve'])} hour block(s), each logged like in the Slots tab.")
                        if st.button(f"✅ Approve AI price for {cid}", key="lobby_approve_btn"):
                            try:
                                for sid in game["to_approve"]:
                                    ops.approve(sid, actor)
                                st.session_state["players_flash"] = (
                                    f"Approved the AI price on {cid} for {start:%a %d %b %H:%M}–{opt['end']:%H:%M}.")
                                st.rerun()
                            except DecisionError as e:
                                st.error(str(e))
                    invited = st.multiselect(f"Invite (up to {at.LOBBY_SPOTS})", partners["partner_uuid"].tolist(),
                                             default=partners["partner_uuid"].head(at.LOBBY_SPOTS).tolist(),
                                             max_selections=at.LOBBY_SPOTS, format_func=short_uuid,
                                             key=f"lobby_invited_{o['player_uuid']}")
                    if invited:
                        drafts = at.lobby_invitations(o.to_dict(), partners, invited, start, minutes, cid,
                                                      game["price_chf"], game["tariff_chf"])
                        st.caption("Invitations · one per person in their language · edit a message before confirming "
                                   "if needed")
                        edited = st.data_editor(
                            drafts.assign(player_uuid=drafts["player_uuid"].map(short_uuid)), hide_index=True,
                            use_container_width=True, disabled=["player_uuid", "role", "language"],
                            key=f"lobby_drafts_{o['player_uuid']}_{opt['slot_key']}_{minutes}_{cid}_"
                                f"{game['price_chf']:.2f}_{'_'.join(invited)}",
                            column_config={"player_uuid": "Player", "role": "Role", "language": "Lang",
                                           "message": st.column_config.TextColumn("Message", width="large")})
                        invitations = drafts.assign(message=edited["message"].tolist()).to_dict("records")
                    if st.button(f"🏸 Create lobby & log {len(invited) + 1 if invited else 0} invitations "
                                 "(demo: not sent)", key="lobby_btn", disabled=not invited, type="primary"):
                        try:
                            r = ops.create_lobby(
                                o["player_uuid"], o["skill_tier"],
                                {"court_id": cid, "slot_key": opt["slot_key"], "minutes": minutes,
                                 "price_chf": game["price_chf"], "tariff_chf": game["tariff_chf"]},
                                invited, invitations, actor)
                            st.session_state["players_flash"] = (
                                f"Lobby {r['lobby_id'][:8]} opened for {start:%a %d %b %H:%M}–{opt['end']:%H:%M} on {cid} "
                                f"at CHF {at.chf_amount(game['price_chf'])}; invitations logged for the organiser and "
                                f"{len(invited)} partner{'s' if len(invited) > 1 else ''}.")
                            st.rerun()
                        except DecisionError as e:
                            st.error(str(e))
                        except Exception as e:  # noqa: BLE001
                            st.error(f"Cannot write to Lakebase: {e}")
        try:
            lobbies = ops.lobbies()
        except Exception as e:  # noqa: BLE001
            st.error(f"Cannot read the lobbies: {e}")
            lobbies = None
        if lobbies is not None and not lobbies.empty:
            st.caption("Open lobbies (latest first) · every action is also in the Action log on the Slots tab")
            st.dataframe(lobbies.assign(player_uuids=lobbies["player_uuids"].map(lambda u: ", ".join(map(short_uuid, u)))),
                         hide_index=True, use_container_width=True,
                         column_config={"slot_start": st.column_config.DatetimeColumn("Game", format="ddd DD.MM HH:mm"),
                                        "duration_minutes": "Minutes", "court_id": "Court",
                                        "created_at": st.column_config.DatetimeColumn("Created", format="DD.MM HH:mm"),
                                        "player_uuids": "Players in", "spots_open": "Spots open"})


# ---------------------------------------------------------------- sponsors
with tab_sponsors:
    how_to_read(guide.SPONSORS)
    ui.section("Sponsors (partenaires) · commercial view",
               "All contracts, delivery against what was promised, renewals and unsold inventory. Sponsors see only "
               "their own contract in the Sponsor Portal (Unity Catalog row filter).")
    contracts = fetch("sponsor_contracts")
    delivery = fetch("sponsor_delivery")
    engagement = fetch("sponsor_engagement")
    if contracts is not None and delivery is not None and engagement is not None:
        if contracts.empty:
            st.info("No sponsor rows visible: run the `setup_sponsors` job task (it maps this app to all sponsors).")
        pace = sr.pacing(delivery)
        view = contracts.merge(pace, on="contract_id", how="left")
        active = view[view["status"] == "active"]
        due = active[active["renewal_due"]]
        k = st.columns(5)
        k[0].metric("Active contracts", len(active))
        k[1].metric("Contracted per month", chf(active["price_chf_month"].sum()))
        k[2].metric("Contract value", chf(active["contract_value_chf"].sum()))
        k[3].metric(f"Renewals ≤ {sr.RENEWAL_WINDOW_DAYS} days", len(due))
        k[4].metric("Behind on delivery", int(active["behind"].fillna(False).sum()),
                    help=f"Cumulative impressions delivered below {sr.BEHIND_PACE:.0%} of what was promised to date")

        flags = np.where(view["behind"].fillna(False), "⚠️ behind", "✅ on track")
        flags = np.where(view["renewal_due"], [f"{f} · 🔁 renewal" for f in flags], flags)
        st.dataframe(
            view.assign(flag=flags)[["flag", "sponsor_name", "package_label", "asset", "end_date", "days_to_end",
                                     "price_chf_month", "promised_impressions_month", "delivered", "promised",
                                     "pace"]],
            hide_index=True, use_container_width=True,
            column_config={
                "flag": "Status", "sponsor_name": "Sponsor", "package_label": "Package", "asset": "Asset",
                "end_date": st.column_config.DateColumn("Ends", format="DD.MM.YYYY"), "days_to_end": "Days left",
                "price_chf_month": st.column_config.NumberColumn("CHF / month", format="%.0f"),
                "promised_impressions_month": st.column_config.NumberColumn("Promised / month", format="%.0f"),
                "delivered": st.column_config.NumberColumn("Delivered to date", format="%.0f"),
                "promised": st.column_config.NumberColumn("Promised to date", format="%.0f"),
                "pace": st.column_config.ProgressColumn("Pacing", format="percent", min_value=0, max_value=1.5),
            })

        fig = go.Figure()
        for cid, g in delivery.sort_values("month").groupby("contract_id"):
            name = contracts.loc[contracts["contract_id"] == cid, "sponsor_name"]
            ratio = pd.to_numeric(g["cum_impressions_delivered"]) / pd.to_numeric(g["cum_impressions_promised"])
            fig.add_scatter(x=pd.to_datetime(g["month"]), y=ratio, mode="lines+markers",
                            name=name.iloc[0] if len(name) else cid)
        fig.add_hline(y=1.0, line_dash="dot", line_color=ui.NAVY, annotation_text="promised")
        fig.add_hline(y=sr.BEHIND_PACE, line_dash="dash", line_color=ui.ORANGE, annotation_text="behind")
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=60, b=10), title="Cumulative delivery vs promise",
                          yaxis_tickformat=".0%",
                          legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"))
        with st.container(border=True):
            st.plotly_chart(fig, use_container_width=True)

        c1, c2 = st.columns(2, gap="medium")
        with c1:
            ui.section(f"Renewals due within {sr.RENEWAL_WINDOW_DAYS} days")
            if due.empty:
                st.caption("None.")
            for r in due.sort_values("days_to_end").itertuples(index=False):
                note = ("behind on delivery: prepare a make-good (bonus impressions or an event day) before the "
                        "renewal talk" if r.behind else "on track: lead with the results")
                st.markdown(f"- **{r.sponsor_name}** · {r.package_label} ({r.asset}) · ends {r.end_date:%d.%m.%Y} "
                            f"({r.days_to_end} days) · pacing {r.pace:.0%} → {note}")
        with c2:
            ui.section("Unsold inventory", "At list prices")
            free = sr.unsold(contracts)
            st.dataframe(free, hide_index=True, use_container_width=True,
                         column_config={"package": "Package", "asset": "Asset",
                                        "list_price_chf_month": st.column_config.NumberColumn("List CHF / month",
                                                                                              format="%.0f")})
            st.caption(f"Up to {chf(free['list_price_chf_month'].sum())} per month at list price.")

        ui.section("Engagement to date", "QR-code scans, promo codes, league matches and event days")
        e = engagement.assign(n=pd.to_numeric(engagement["activations"]),
                              people=pd.to_numeric(engagement["participants"]),
                              amount=pd.to_numeric(engagement["amount_chf"]))
        summary = (e.groupby(["contract_id", "activation_type"])
                   .agg(activations=("n", "sum"), people=("people", "sum"), amount_chf=("amount", lambda x: x.sum(min_count=1)),
                        hidden_months=("suppressed", "sum")).reset_index()
                   .merge(contracts[["contract_id", "sponsor_name"]], on="contract_id"))
        summary["activation_type"] = summary["activation_type"].map(sr.ACTIVATION_LABEL)
        st.dataframe(summary[["sponsor_name", "activation_type", "activations", "people", "amount_chf",
                              "hidden_months"]], hide_index=True, use_container_width=True,
                     column_config={"sponsor_name": "Sponsor", "activation_type": "Activation",
                                    "activations": st.column_config.NumberColumn("Count", format="%.0f"),
                                    "people": st.column_config.NumberColumn("People", format="%.0f"),
                                    "amount_chf": st.column_config.NumberColumn("Spend CHF", format="%.0f"),
                                    "hidden_months": st.column_config.NumberColumn(
                                        f"Months < {sr.K_ANONYMITY_MIN} (hidden)", format="%d")})

# ---------------------------------------------------------------- genie
with tab_genie:
    how_to_read(guide.GENIE)
    ui.section("Ask Genie (demandez à Genie)",
               f"Questions in French or English on the gold tables · space “{SETTINGS.genie_space_title}”")
    if backend.name != "live":
        st.info(
            "Genie needs a live Databricks connection. Deploy the app (or set Databricks auth and "
            "DATABRICKS_WAREHOUSE_ID locally) and run the `setup_genie` job task. Try these questions then:"
        )
        for q in SAMPLE_QUESTIONS:
            st.markdown(f"- {q}")
    else:
        ss = st.session_state
        ss.setdefault("genie_conversation_id", None)
        ss.setdefault("genie_history", [])
        top = st.columns([3, 1])
        if top[1].button("🆕 New conversation"):
            ss.genie_conversation_id = None
            ss.genie_history = []
        picked = None
        cols = st.columns(len(SAMPLE_QUESTIONS))
        for i, q in enumerate(SAMPLE_QUESTIONS):
            if cols[i].button(q, key=f"sample_{i}", use_container_width=True):
                picked = q
        with st.form("genie_form", clear_on_submit=True):
            typed = st.text_input("Your question (votre question)", placeholder="Ex. Taux d'occupation du mardi midi ?")
            submitted = st.form_submit_button("Ask")
        question = picked or (typed if submitted and typed.strip() else None)
        if question:
            with st.spinner("Genie is thinking…"):
                try:
                    genie = get_genie(backend, backend.name)
                    ans = genie.ask(question, ss.genie_conversation_id)
                    ss.genie_conversation_id = ans.conversation_id
                    ss.genie_history.append((question, ans))
                except Exception as e:  # noqa: BLE001
                    st.error(f"Genie request failed: {e}")
        for q, ans in reversed(ss.genie_history):
            with st.chat_message("user"):
                st.write(q)
            with st.chat_message("assistant"):
                if ans.error:
                    st.error(ans.error)
                if ans.text:
                    st.markdown(ans.text)
                elif not ans.sql and not ans.error:
                    st.write(f"Status: {ans.status}")
                if ans.sql:
                    with st.expander("Generated SQL"):
                        if ans.sql_description:
                            st.caption(ans.sql_description)
                        st.code(ans.sql, language="sql")
                if ans.result is not None:
                    st.dataframe(ans.result, hide_index=True, use_container_width=True)
                if ans.suggested_questions:
                    st.caption("Follow-ups: " + " · ".join(ans.suggested_questions))
        if ss.genie_conversation_id:
            st.caption(f"Conversation {ss.genie_conversation_id} · follow-up questions keep the context.")
