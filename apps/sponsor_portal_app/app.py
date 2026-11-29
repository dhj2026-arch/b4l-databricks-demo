"""B4L Sponsor Portal: media kit, package calculator, my sponsorship, methodology & privacy.

The media kit is read by the app's service principal (gold.sponsor_metrics only). "My sponsorship" is read with the
signed-in user's token; a Unity Catalog row filter limits it to the sponsor that user is mapped to.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import sponsor_rules as sr
import ui

ui.setup("B4L Sponsor Portal")

SETTINGS = data.Settings()
TOKEN = st.context.headers.get("X-Forwarded-Access-Token")
EMAIL = st.context.headers.get("X-Forwarded-Email") or ""
P = data.portal(SETTINGS, TOKEN)


@st.cache_data(ttl=600, show_spinner=False)
def metrics() -> pd.DataFrame:
    return P.metrics()


@st.cache_data(ttl=300, show_spinner=False)
def mine(_who: str) -> tuple[str, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return P.whoami(), P.my_contracts(), P.my_delivery(), P.my_engagement()


def month_label(m, partial: bool) -> str:
    return pd.Timestamp(m).strftime("%b %Y") + (" (partial)" if partial else "")


def chf(x: float) -> str:
    return f"CHF {x:,.0f}".replace(",", "'")


def num(x: float) -> str:
    return f"{x:,.0f}".replace(",", "'")


ui.header("B4L Sponsor Portal", "Fondation B4L · Smart Badminton Center, Lausanne · Espace partenaires",
          [("Preview · fictitious companies, synthetic data", ""),
           *([("Mock mode", "warn")] if P.name == "mock" else []),
           *([(f"Signed in: {EMAIL}", "ok")] if EMAIL else [])])

try:
    M = metrics()
except Exception as e:  # noqa: BLE001
    st.error(f"Could not read the media kit: {e}")
    st.stop()

MONTHS = sorted(M["month"].unique())
FULL = sr.full_months(M)
PARTIAL = {m: m not in FULL for m in MONTHS}
LAST_FULL = FULL[-1] if FULL else MONTHS[-1]

kit, calc, my, method = st.tabs(["📊 Media kit", "🧮 Package calculator", "🤝 My sponsorship",
                                 "🔒 Methodology & privacy"])

# ---------------------------------------------------------------- media kit
with kit:
    ui.section(f"Audience · {month_label(LAST_FULL, False)}", "Who you reach at B4L in the last full month")
    cur = M[M["month"] == LAST_FULL]
    seg, halls = cur[cur["metric_group"] == "segment"], cur[cur["metric_group"] == "hall_zone"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Players (distinct)", num(seg["unique_players"].fillna(0).sum()))
    c2.metric("Player visits", num(halls["player_visits"].fillna(0).sum()))
    c3.metric("Reception footfall", num(halls["check_in_persons"].fillna(0).sum()))
    c4.metric("Court-hours played", num(halls["court_hours"].fillna(0).sum()))

    trend = M[M["metric_group"] == "hall_zone"].copy()
    fig = go.Figure()
    for (hall, g), color in zip(trend.groupby("metric_key"), (ui.BLUE, ui.MID_BLUE, ui.GREEN)):
        fig.add_bar(x=[month_label(m, PARTIAL[m]) for m in g["month"]], y=g["player_visits"], name=hall,
                    marker_color=color)
    fig.update_layout(barmode="stack", height=320, margin=dict(l=10, r=10, t=60, b=10), bargap=0.3,
                      title="Player visits per month by hall",
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"))
    with st.container(border=True):
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Partial months: the first month of history and the current month to date.")

    ui.section("Who plays, and when", "Last full month")
    cols = st.columns(3)
    for col, (group, title) in zip(cols, [("segment", "Segment"), ("age_band", "Age band"),
                                          ("time_band", "Time of day")]):
        g = cur[cur["metric_group"] == group]
        col.dataframe(pd.DataFrame({
            title: g["metric_key"].str.replace("_", " ").str.capitalize(),
            "Players": [sr.show(v, s) for v, s in zip(g["unique_players"], g["suppressed"])],
            "Visits": [sr.show(v, s) for v, s in zip(g["player_visits"], g["suppressed"])],
        }), hide_index=True, use_container_width=True)
    st.caption(f"Groups with fewer than {sr.K_ANONYMITY_MIN} players show “<{sr.K_ANONYMITY_MIN}” (k-anonymity).")

# ---------------------------------------------------------------- package calculator
with calc:
    ui.section("Package calculator",
               "Indicative prices in CHF excl. VAT and estimated impressions from the last full months. These are "
               "assumptions for the demo, not an offer; final terms subject to availability.")
    options = sr.lines()
    left, right = st.columns([2, 3], gap="medium")
    with left, st.container(border=True):
        picks = st.multiselect("Packages", options, default=[options[0], options[-1]],
                               format_func=lambda x: sr.line_label(*x))
        term = st.radio("Term", list(sr.TERM_DISCOUNT), index=1, horizontal=True,
                        format_func=lambda t: f"{t} months" + (f" (−{sr.TERM_DISCOUNT[t]:.0%})"
                                                                 if sr.TERM_DISCOUNT[t] else ""))
    if not picks:
        right.info("Pick at least one package to see a quote.")
    if picks:
        q = sr.quote(M, picks, term)
        tot = sr.quote_total(q)
        with right:
            c1, c2 = st.columns(2)
            c1.metric("Price per month", chf(tot["price_chf_month"]))
            c2.metric(f"Total over {term} months", chf(tot["total_chf"]))
            c3, c4 = st.columns(2)
            c3.metric("Impressions per month", num(tot["impressions_month"]))
            c4.metric("Cost per 1,000 impressions", f"CHF {tot['cpm_chf']:.2f}" if tot["cpm_chf"] else "—")
        st.dataframe(q.rename(columns={
            "package": "Package", "asset": "Asset", "term_months": "Months", "impressions_month": "Impressions / month",
            "list_price_chf_month": "List CHF / month", "term_discount": "Discount", "price_chf_month": "CHF / month",
            "total_chf": "Total CHF", "impressions_term": "Impressions over term", "cpm_chf": "CHF per 1,000",
        }), hide_index=True, use_container_width=True,
            column_config={"Discount": st.column_config.NumberColumn(format="percent")})
        st.download_button("⬇️ Download proposal (CSV)", sr.proposal_csv(q, LAST_FULL),
                           "b4l_sponsorship_proposal.csv", "text/csv", type="primary")
    with st.expander("How impressions are estimated"):
        st.dataframe(pd.DataFrame([
            {"Package": sr.PACKAGE_LABEL[p], "Counts": sr.CONTACT_LABEL[c], "Impressions each": w}
            for p, comps in sr.IMPRESSION_COMPONENTS.items() for c, w in comps
        ]), hide_index=True, use_container_width=True)

# ---------------------------------------------------------------- my sponsorship
with my:
    try:
        who, C, D, E = mine(EMAIL or "local")
        st.caption(f"Signed in as **{who}**. You only see the sponsor your account is linked to (Unity Catalog row "
                   "filter).")
    except Exception as e:  # noqa: BLE001
        C = None
        st.error(f"Could not read your sponsorship as the signed-in user: {e}")
    if C is None:
        pass
    elif C.empty:
        st.info("Your account is not linked to a sponsor. Contact partenariats@b4l.ch to get access.")
    else:
        ui.section(C["sponsor_name"].iloc[0], "Your contracts, delivery against what was promised, and engagement")
        pace = sr.pacing(D).set_index("contract_id")
        for c in C.itertuples(index=False):
            with st.container(border=True):
                st.markdown(f"#### {c.package_label} · {c.asset}")
                st.caption(f"Contract {c.contract_id} · {c.start_date:%d.%m.%Y} – {c.end_date:%d.%m.%Y} · "
                           f"{chf(c.price_chf_month)} per month · promised {num(c.promised_impressions_month)} "
                           "impressions per month")
                p = pace.loc[c.contract_id] if c.contract_id in pace.index else None
                k1, k2, k3, k4 = st.columns(4)
                if p is not None:
                    k1.metric("Impressions to date", num(p["delivered"]), f"{p['delivered'] - p['promised']:+,.0f} vs "
                              "promised".replace(",", "'"))
                    k2.metric("Pacing", f"{p['pace']:.0%}", f"{(p['pace'] - 1) * 100:+.0f} pts vs promised",
                              help=f"Delivered / promised to date; below {sr.BEHIND_PACE:.0%} counts as behind")
                d = D[D["contract_id"] == c.contract_id]
                last = d[~d["is_partial_month"]].tail(1)
                k3.metric("Players reached (last full month)", sr.show(last["unique_players"].iloc[0]) if len(last)
                          else "—")
                k4.metric("Days to contract end", c.days_to_end, "renewal window" if c.renewal_due else None,
                          delta_color="off")
                labels = [month_label(m, pp) for m, pp in zip(d["month"], d["is_partial_month"])]
                fig = go.Figure()
                fig.add_bar(x=labels, y=d["impressions_delivered"], name="Delivered", marker_color=ui.BLUE)
                fig.add_bar(x=labels, y=d["impressions_promised"], name="Promised", marker_color=ui.LIGHT)
                fig.add_scatter(x=labels, y=d["cum_impressions_delivered"], name="Delivered (cumulative)", yaxis="y2",
                                line=dict(color=ui.NAVY, width=3))
                fig.add_scatter(x=labels, y=d["cum_impressions_promised"], name="Promised (cumulative)", yaxis="y2",
                                line=dict(dash="dot", color=ui.ORANGE, width=2))
                fig.update_layout(barmode="group", height=340, margin=dict(l=10, r=10, t=60, b=10), bargap=0.3,
                                  legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"),
                                  title="Impressions per month", yaxis2=dict(overlaying="y", side="right", showgrid=False))
                st.plotly_chart(fig, use_container_width=True)

                e = E[E["contract_id"] == c.contract_id]
                if e.empty:
                    st.caption("No activations recorded yet.")
                    continue
                st.markdown("**Engagement**")
                view = e.assign(
                    Month=[month_label(m, False) for m in e["month"]],
                    Activation=e["activation_type"].map(sr.ACTIVATION_LABEL),
                    Count=[sr.show(v, s) for v, s in zip(e["activations"], e["suppressed"])],
                    People=[sr.show(v, s) for v, s in zip(e["participants"], e["suppressed"])],
                    Amount=[("—" if pd.isna(a) else chf(a)) for a in e["amount_chf"]],
                )
                st.dataframe(view.pivot_table(index="Month", columns="Activation", values="People", aggfunc="first",
                                              sort=False).fillna("—"), use_container_width=True)
                st.caption("People per activation type and month: QR-code scans and promo codes count players, league "
                           f"matches count players taking part, event days count attendance. “<{sr.K_ANONYMITY_MIN}” "
                           "hides small groups.")

# ---------------------------------------------------------------- methodology & privacy
with method:
    ui.section("How we count", "Contacts, impressions, promises and engagement")
    st.markdown(
        "- **Contacts** come from completed court bookings: each player on court is one visit; reception footfall "
        "counts everyone checked in once per booking.\n"
        "- **Impressions** = contacts × an exposure factor per package (table below). Factors are B4L assumptions "
        "for this preview.\n"
        "- **Promised impressions** are the media-kit estimate at signature; delivery is compared month by month, "
        "pro rata for partial months.\n"
        "- **Engagement**: QR-code scans and promo-code redemptions attributed to your activation, league matches, "
        "and event-day attendance.")
    st.dataframe(pd.DataFrame([
        {"Package": sr.PACKAGE_LABEL[p], "Counts": sr.CONTACT_LABEL[c], "Impressions each": w}
        for p, comps in sr.IMPRESSION_COMPONENTS.items() for c, w in comps
    ]), hide_index=True, use_container_width=True)
    ui.section("Privacy", "What sponsors can and cannot see")
    st.markdown(
        f"- Sponsors never receive personal data: players are pseudonymised (keyed hash) before any reporting.\n"
        f"- Every figure covers at least {sr.K_ANONYMITY_MIN} people; smaller groups are hidden.\n"
        "- Your reporting is filtered in Unity Catalog to your own sponsor; other sponsors' contracts and results are "
        "not visible to you.\n"
        "- This portal's own service account can read the anonymous media kit only.")
    ui.section("Live access check", "Runs a count on each table as this portal's service account")
    if st.button("Run access check"):
        rows = P.app_access()
        st.caption(f"Portal service account: `{P.app_identity()}`")
        st.dataframe(pd.DataFrame([
            {"Data": label, "Table": f"gold.{table}", "Readable by the portal": "✅ yes" if ok else "⛔ no",
             "Detail": detail}
            for label, table, ok, detail in rows
        ]), hide_index=True, use_container_width=True)
