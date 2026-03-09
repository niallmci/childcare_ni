import json
import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st


st.set_page_config(page_title="Childcare NI — Financial Story", page_icon="📊", layout="wide")

DATA_PATH = Path(__file__).parent / "data" / "wee_care.json"
MODEL = os.getenv("NARRATIVE_MODEL", "gpt-4o-mini")

MONTH_NAMES = {
    "01": "Jan",
    "02": "Feb",
    "03": "Mar",
    "04": "Apr",
    "05": "May",
    "06": "Jun",
    "07": "Jul",
    "08": "Aug",
    "09": "Sep",
    "10": "Oct",
    "11": "Nov",
    "12": "Dec",
}


@st.cache_data
def load_data():
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def year_label(iso_date):
    parts = iso_date.split("-")
    return f"{MONTH_NAMES.get(parts[1], parts[1])} {parts[0]}"


def fmt_money(val):
    if val is None:
        return "N/A"
    if abs(val) >= 1_000_000:
        return f"£{val / 1_000_000:.1f}M"
    if abs(val) >= 1_000:
        return f"£{val / 1_000:.0f}K"
    return f"£{val:,.0f}"


def pct_change(curr, prev):
    if curr is None or prev in (None, 0):
        return None
    return (curr - prev) / prev * 100


def safe_pct(num, den):
    if num is None or den in (None, 0):
        return None
    return num / den * 100


@st.cache_data(ttl=3600)
def generate_llm_story(payload):
    api_key = st.secrets.get("OPENAI_API_KEY", os.getenv("OPENAI_API_KEY", ""))
    if not api_key:
        return None

    prompt = (
        "You are writing a neutral, plain-English financial summary for members of the public in Northern Ireland. "
        "Keep language simple (age 14+ reading level). Avoid jargon. Avoid accusations. "
        "If you mention dividends, explain they are money paid to owners/shareholders. "
        "If trends seem counterintuitive (for example profit up but profit per pound down), add a short plain-language explanation. "
        "Let numbers lead. Return strict JSON with keys: headline (string), bullets (array of 3 short strings), caution (string)."
    )

    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": MODEL,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(payload)},
            ],
            "temperature": 0.2,
        },
        timeout=20,
    )
    response.raise_for_status()
    text = response.json()["choices"][0]["message"]["content"]
    return json.loads(text)


raw = load_data()
profile = raw.get("profile", {})
officers = raw.get("officers", {})
psc = raw.get("psc", {})
financials = raw.get("financials", {})

FULL_YEARS = sorted(yr for yr in financials if financials[yr].get("turnover"))
ALL_YEARS = sorted(financials.keys())
FULL_LABELS = [year_label(y) for y in FULL_YEARS]

if len(FULL_YEARS) < 2:
    st.error("Not enough full-year turnover data to build the story.")
    st.stop()


def get(year, field, default=0):
    return financials.get(year, {}).get(field, default)


latest = FULL_YEARS[-1]
prev = FULL_YEARS[-2]

company_name = profile.get("company_name", "")
company_number = profile.get("company_number", "")

st.title(company_name)
st.caption(
    f"Company No. {company_number} | Incorporated {profile.get('date_of_creation', 'N/A')} | "
    f"Data source: Companies House public filings"
)

turnover_latest = get(latest, "turnover")
turnover_prev = get(prev, "turnover")
profit_latest = get(latest, "net_profit")
profit_prev = get(prev, "net_profit")
dividends_latest = get(latest, "dividends_paid")
dividends_prev = get(prev, "dividends_paid")
margin_latest = safe_pct(profit_latest, turnover_latest)
margin_prev = safe_pct(profit_prev, turnover_prev)

story_payload = {
    "company_name": company_name,
    "latest_period": year_label(latest),
    "previous_period": year_label(prev),
    "revenue_latest_gbp": turnover_latest,
    "revenue_change_pct": pct_change(turnover_latest, turnover_prev),
    "profit_latest_gbp": profit_latest,
    "profit_change_pct": pct_change(profit_latest, profit_prev),
    "dividends_latest_gbp": dividends_latest,
    "dividends_change_pct": pct_change(dividends_latest, dividends_prev),
    "profit_margin_latest_pct": margin_latest,
    "profit_margin_previous_pct": margin_prev,
}

ai_story = None
try:
    ai_story = generate_llm_story(story_payload)
except Exception:
    ai_story = None

st.subheader("In short")
if ai_story:
    st.markdown(f"**{ai_story.get('headline', '')}**")
    for bullet in ai_story.get("bullets", []):
        st.markdown(f"- {bullet}")
    caution = ai_story.get("caution", "")
    if caution:
        st.caption(caution)
else:
    rev_chg = pct_change(turnover_latest, turnover_prev)
    prof_chg = pct_change(profit_latest, profit_prev)
    div_chg = pct_change(dividends_latest, dividends_prev)
    if rev_chg is not None:
        st.markdown(
            f"- In {year_label(latest)}, revenue was **{fmt_money(turnover_latest)}** "
            f"({rev_chg:+.1f}% vs {year_label(prev)})."
        )
    if prof_chg is not None and margin_latest is not None:
        st.markdown(
            f"- Net profit was **{fmt_money(profit_latest)}** "
            f"({prof_chg:+.1f}% year-on-year), with margin at **{margin_latest:.1f}%**."
        )
    if div_chg is not None:
        st.markdown(
            f"- Money paid to shareholders (dividends) was **{fmt_money(dividends_latest)}** "
            f"({div_chg:+.1f}% vs the prior year)."
        )
    st.caption("This summary is generated directly from filed figures.")

st.markdown("---")
st.subheader("1) What changed this year?")
st.markdown("These are the most important changes compared with the previous filing year.")
rev_chg = pct_change(turnover_latest, turnover_prev)
prof_chg = pct_change(profit_latest, profit_prev)
div_chg = pct_change(dividends_latest, dividends_prev)
margin_delta = (margin_latest - margin_prev) if margin_latest is not None and margin_prev is not None else None

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric(
        "Money coming in (revenue)",
        fmt_money(turnover_latest),
        f"{rev_chg:+.1f}%" if rev_chg is not None else None,
        help="Total money the company received from customers.",
    )
with c2:
    st.metric(
        "Profit after tax",
        fmt_money(profit_latest),
        f"{prof_chg:+.1f}%" if prof_chg is not None else None,
        help="Money left after wages, bills, and tax.",
    )
with c3:
    st.metric(
        "Profit from each £1",
        f"{margin_latest:.1f}p" if margin_latest is not None else "N/A",
        f"{margin_delta:+.1f}p" if margin_delta is not None else None,
        help="How much of each £1 of revenue stays as profit.",
    )
with c4:
    st.metric(
        "Paid to shareholders",
        fmt_money(dividends_latest),
        f"{div_chg:+.1f}%" if div_chg is not None else None,
        help="Dividends are profits paid out to owners, rather than kept in the business.",
    )

st.caption(
    "Quick guide: revenue is customer money in, profit is what remains after costs, "
    "profit per £1 is efficiency, and dividends are owner payouts."
)

counter_points = []
if prof_chg is not None and margin_delta is not None and prof_chg > 0 and margin_delta < 0:
    counter_points.append(
        "Profit rose in cash terms, but profit from each £1 fell. This usually means costs rose faster than revenue."
    )
if rev_chg is not None and prof_chg is not None and rev_chg > 0 and prof_chg < 0:
    counter_points.append(
        "Revenue rose but profit fell. This can happen when wage, energy, rent, or financing costs rise."
    )
if div_chg is not None and prof_chg is not None and div_chg > prof_chg:
    counter_points.append(
        "Payouts to shareholders grew faster than profit in this year."
    )

if counter_points:
    st.markdown("**Why this might feel surprising**")
    for point in counter_points:
        st.markdown(f"- {point}")

st.markdown("---")
st.subheader("2) Where each £1 went")
st.markdown("This breaks the latest year into pence per £1 of revenue.")

staff = get(latest, "staff_costs")
other_costs = max(get(latest, "cost_of_sales") - staff, 0)
admin = get(latest, "admin_expenses")
tax_paid = get(latest, "tax")
retained = max(profit_latest - dividends_latest, 0)

spend_parts = [
    ("Staff", staff, "#10b981"),
    ("Other direct costs", other_costs, "#f59e0b"),
    ("Admin", admin, "#64748b"),
    ("Tax", tax_paid, "#a8a29e"),
    ("Dividends", dividends_latest, "#f43f5e"),
    ("Retained in business", retained, "#8b5cf6"),
]
spend_df = pd.DataFrame(spend_parts, columns=["Part", "Amount", "Color"])
spend_df["PerPound"] = spend_df["Amount"].apply(lambda v: (v / turnover_latest) if turnover_latest else 0)
spend_df = spend_df.sort_values("PerPound", ascending=True)

fig_breakdown = go.Figure(
    go.Bar(
        x=spend_df["PerPound"],
        y=spend_df["Part"],
        orientation="h",
        marker_color=spend_df["Color"],
        text=[f"{v*100:.1f}p" for v in spend_df["PerPound"]],
        textposition="outside",
    )
)
fig_breakdown.update_layout(
    xaxis_title="Pence per £1 of revenue",
    yaxis_title="",
    height=380,
    margin=dict(l=10, r=10, t=10, b=40),
)
st.plotly_chart(fig_breakdown, use_container_width=True)
staff_pct = safe_pct(staff, turnover_latest)
div_pct = safe_pct(dividends_latest, turnover_latest)
st.caption(
    f"Latest year: staff costs were {staff_pct:.1f}% of revenue; "
    f"dividends were {div_pct:.1f}% of revenue."
    if staff_pct is not None and div_pct is not None
    else "Latest-year share breakdown from filed figures."
)
st.caption("Note: dividends are not an operating cost. They are profit distributed to owners.")

st.markdown("---")
st.subheader("3) Trend over time")
st.markdown("Revenue, profit and dividends side by side can show who benefited as the business grew.")

fig_trend = go.Figure()
fig_trend.add_trace(
    go.Bar(name="Revenue", x=FULL_LABELS, y=[get(y, "turnover") for y in FULL_YEARS], marker_color="#3b82f6")
)
fig_trend.add_trace(
    go.Scatter(
        name="Net profit",
        x=FULL_LABELS,
        y=[get(y, "net_profit") for y in FULL_YEARS],
        mode="lines+markers",
        line=dict(color="#8b5cf6", width=3),
    )
)
fig_trend.add_trace(
    go.Scatter(
        name="Dividends",
        x=FULL_LABELS,
        y=[get(y, "dividends_paid") for y in FULL_YEARS],
        mode="lines+markers",
        line=dict(color="#f43f5e", width=3, dash="dot"),
    )
)
fig_trend.update_layout(height=400, legend=dict(orientation="h", y=1.02, x=1, xanchor="right"))
fig_trend.update_yaxes(title_text="£")
st.plotly_chart(fig_trend, use_container_width=True)

st.markdown("---")
st.subheader("4) Staff costs, team size, and who benefited")
st.markdown(
    "This view compares staff spending and employee numbers with revenue, profit, and shareholder payouts over the same years."
)

series_years = FULL_YEARS
series_labels = [year_label(y) for y in series_years]
staff_cost_series = [get(y, "staff_costs", None) for y in series_years]
employee_series = [get(y, "avg_employees", None) for y in series_years]
revenue_series = [get(y, "turnover", None) for y in series_years]
profit_series = [get(y, "net_profit", None) for y in series_years]
dividend_series = [get(y, "dividends_paid", None) for y in series_years]

view_mode = st.radio(
    "How to view the comparison",
    ["Indexed growth (first year = 100)", "Actual values"],
    horizontal=True,
)

if view_mode == "Indexed growth (first year = 100)":
    # Indexing makes different units comparable on one chart.
    fig_staff = go.Figure()
    fig_staff.add_trace(
        go.Scatter(
            name="Staff costs",
            x=series_labels,
            y=[((v / staff_cost_series[0]) * 100) if v and staff_cost_series[0] else None for v in staff_cost_series],
            mode="lines+markers",
            line=dict(color="#10b981", width=3),
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Employees",
            x=series_labels,
            y=[((v / employee_series[0]) * 100) if v and employee_series[0] else None for v in employee_series],
            mode="lines+markers",
            line=dict(color="#14b8a6", width=3),
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Revenue",
            x=series_labels,
            y=[((v / revenue_series[0]) * 100) if v and revenue_series[0] else None for v in revenue_series],
            mode="lines+markers",
            line=dict(color="#3b82f6", width=2),
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Net profit",
            x=series_labels,
            y=[((v / profit_series[0]) * 100) if v and profit_series[0] else None for v in profit_series],
            mode="lines+markers",
            line=dict(color="#8b5cf6", width=2),
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Dividends",
            x=series_labels,
            y=[((v / dividend_series[0]) * 100) if v and dividend_series[0] else None for v in dividend_series],
            mode="lines+markers",
            line=dict(color="#f43f5e", width=2, dash="dot"),
        )
    )
    fig_staff.update_layout(
        height=430,
        yaxis_title="Index (first year = 100)",
        legend=dict(orientation="h", y=1.02, x=1, xanchor="right"),
    )
    st.plotly_chart(fig_staff, use_container_width=True)
else:
    fig_staff = go.Figure()
    fig_staff.add_trace(
        go.Bar(
            name="Staff costs",
            x=series_labels,
            y=staff_cost_series,
            marker_color="#10b981",
            opacity=0.8,
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Revenue",
            x=series_labels,
            y=revenue_series,
            mode="lines+markers",
            line=dict(color="#3b82f6", width=3),
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Net profit",
            x=series_labels,
            y=profit_series,
            mode="lines+markers",
            line=dict(color="#8b5cf6", width=2),
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Dividends",
            x=series_labels,
            y=dividend_series,
            mode="lines+markers",
            line=dict(color="#f43f5e", width=2, dash="dot"),
        )
    )
    fig_staff.add_trace(
        go.Scatter(
            name="Employees (right axis)",
            x=series_labels,
            y=employee_series,
            mode="lines+markers",
            line=dict(color="#14b8a6", width=3),
            yaxis="y2",
        )
    )
    fig_staff.update_layout(
        height=430,
        yaxis=dict(title="£"),
        yaxis2=dict(title="Employees", overlaying="y", side="right"),
        legend=dict(orientation="h", y=1.02, x=1, xanchor="right"),
    )
    st.plotly_chart(fig_staff, use_container_width=True)

def first_last_change(values):
    valid = [v for v in values if v not in (None, 0)]
    if len(valid) < 2:
        return None
    return (valid[-1] - valid[0]) / valid[0] * 100


staff_change = first_last_change(staff_cost_series)
employees_change = first_last_change(employee_series)
revenue_change = first_last_change(revenue_series)
profit_change = first_last_change(profit_series)
dividends_change = first_last_change(dividend_series)

summary_points = []
if staff_change is not None and employees_change is not None:
    summary_points.append(
        f"Staff costs changed **{staff_change:+.1f}%** while employee numbers changed **{employees_change:+.1f}%**."
    )
if revenue_change is not None and staff_change is not None:
    summary_points.append(
        f"Revenue changed **{revenue_change:+.1f}%** versus staff costs at **{staff_change:+.1f}%**."
    )
if profit_change is not None and dividends_change is not None:
    summary_points.append(
        f"Net profit changed **{profit_change:+.1f}%**, while dividends changed **{dividends_change:+.1f}%**."
    )

if summary_points:
    st.markdown("**What this suggests from the filed data**")
    for point in summary_points:
        st.markdown(f"- {point}")

with st.expander("Advanced details"):
    st.markdown("These are the underlying figures used to build the story above.")

    ratio_rows = []
    for yr in FULL_YEARS:
        turnover = get(yr, "turnover")
        net_profit = get(yr, "net_profit")
        dividends = get(yr, "dividends_paid")
        profit_margin = safe_pct(net_profit, turnover)
        staff_ratio = safe_pct(get(yr, "staff_costs"), turnover)
        div_ratio = safe_pct(dividends, net_profit)
        ratio_rows.append(
            {
                "Year": year_label(yr),
                "Revenue": fmt_money(turnover),
                "Net Profit": fmt_money(net_profit),
                "Profit Margin": f"{profit_margin:.1f}%" if profit_margin is not None else "N/A",
                "Staff / Revenue": f"{staff_ratio:.1f}%" if staff_ratio is not None else "N/A",
                "Dividends / Profit": f"{div_ratio:.1f}%" if div_ratio is not None else "N/A",
            }
        )
    st.dataframe(pd.DataFrame(ratio_rows), use_container_width=True, hide_index=True)

    fields = [
        ("turnover", "Revenue"),
        ("cost_of_sales", "Cost of sales"),
        ("gross_profit", "Gross profit"),
        ("admin_expenses", "Admin expenses"),
        ("tax", "Tax"),
        ("net_profit", "Net profit"),
        ("dividends_paid", "Dividends paid"),
        ("staff_costs", "Staff costs"),
        ("wages", "Wages"),
        ("avg_employees", "Average employees"),
        ("fixed_assets", "Fixed assets"),
        ("current_assets", "Current assets"),
        ("cash", "Cash"),
        ("creditors_within_year", "Creditors <1 year"),
        ("net_assets", "Net assets"),
    ]
    table = {}
    for yr in ALL_YEARS:
        col = {}
        for key, label in fields:
            val = get(yr, key, None)
            if val is None:
                col[label] = ""
            elif key == "avg_employees":
                col[label] = f"{int(val)}"
            else:
                col[label] = f"£{val:,.0f}"
        table[year_label(yr)] = col
    st.dataframe(pd.DataFrame(table), use_container_width=True)

    st.markdown("**Company details**")
    addr = profile.get("registered_office_address", {})
    address_parts = [addr.get("address_line_1", ""), addr.get("address_line_2", ""), addr.get("locality", ""), addr.get("postal_code", "")]
    st.markdown(f"- Status: {profile.get('company_status', '').title()}")
    st.markdown(f"- Type: {profile.get('type', '').replace('-', ' ').title()}")
    st.markdown(f"- Address: {', '.join(p for p in address_parts if p)}")

    officer_rows = []
    for o in officers.get("items", []):
        officer_rows.append(
            {
                "Name": o.get("name", ""),
                "Role": o.get("officer_role", "").replace("-", " ").title(),
                "Appointed": o.get("appointed_on", ""),
                "Status": "Resigned" if o.get("resigned_on") else "Active",
            }
        )
    if officer_rows:
        st.dataframe(pd.DataFrame(officer_rows), use_container_width=True, hide_index=True)

    psc_rows = []
    for p in psc.get("items", []):
        psc_rows.append(
            {
                "Name": p.get("name", ""),
                "Control": ", ".join(n.replace("-", " ") for n in p.get("natures_of_control", [])),
                "Status": "Ceased" if p.get("ceased_on") else "Active",
            }
        )
    if psc_rows:
        st.dataframe(pd.DataFrame(psc_rows), use_container_width=True, hide_index=True)

with st.expander("Plain-English glossary"):
    st.markdown("- **Revenue:** all money coming in from services.")
    st.markdown("- **Net profit:** what is left after all costs and tax.")
    st.markdown("- **Dividends:** profit paid out to shareholders.")
    st.markdown("- **Net assets:** what the company owns minus what it owes.")
    st.markdown("- **Profit from each £1:** how many pence of each pound stayed as profit.")
