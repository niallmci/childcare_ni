import json
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


st.set_page_config(
    page_title="Childcare NI — Financial Profile",
    page_icon="\U0001f4ca",
    layout="wide",
)

# --- Load static data ---
DATA_PATH = Path(__file__).parent / "data" / "wee_care.json"


@st.cache_data
def load_data():
    with open(DATA_PATH) as f:
        return json.load(f)


raw = load_data()
profile = raw["profile"]
officers = raw["officers"]
psc = raw["psc"]
financials = raw["financials"]

FULL_YEARS = sorted(yr for yr in financials if financials[yr].get("turnover"))
ALL_YEARS = sorted(financials.keys())

# Readable year labels: "2025-04-30" → "Apr 2025"
MONTH_NAMES = {
    "01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun",
    "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec",
}


def year_label(iso_date):
    parts = iso_date.split("-")
    return f"{MONTH_NAMES.get(parts[1], parts[1])} {parts[0]}"


FULL_LABELS = [year_label(y) for y in FULL_YEARS]
ALL_LABELS = [year_label(y) for y in ALL_YEARS]


def get(year, field, default=0):
    return financials.get(year, {}).get(field, default)


# ── Palette ──
BLUE = "#3b82f6"
SLATE = "#64748b"
EMERALD = "#10b981"
AMBER = "#f59e0b"
ROSE = "#f43f5e"
VIOLET = "#8b5cf6"
STONE = "#a8a29e"
CYAN = "#06b6d4"


# ─────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────
company_name = profile.get("company_name", "")
company_number = profile.get("company_number", "")

st.markdown(
    f"<h2 style='margin-bottom:0;'>{company_name}</h2>"
    f"<span style='color:#888;'>Company No. {company_number} &middot; "
    f"SIC {', '.join(profile.get('sic_codes', []))} &middot; "
    f"Incorporated {profile.get('date_of_creation', 'N/A')}</span>",
    unsafe_allow_html=True,
)
st.markdown("")

# ─────────────────────────────────────────────
# KEY FIGURES — latest year
# ─────────────────────────────────────────────
latest = FULL_YEARS[-1]
prev = FULL_YEARS[-2]

turnover_chg = (get(latest, "turnover") - get(prev, "turnover")) / get(prev, "turnover") * 100
profit_chg = (get(latest, "net_profit") - get(prev, "net_profit")) / get(prev, "net_profit") * 100
staff_chg = (get(latest, "staff_costs") - get(prev, "staff_costs")) / get(prev, "staff_costs") * 100

cols = st.columns(6)
with cols[0]:
    st.metric("Revenue", f"\u00a3{get(latest,'turnover')/1e6:.1f}M", f"{turnover_chg:+.0f}%")
with cols[1]:
    st.metric("Net Profit", f"\u00a3{get(latest,'net_profit')/1e6:.2f}M", f"{profit_chg:+.0f}%")
with cols[2]:
    margin = get(latest, "net_profit") / get(latest, "turnover") * 100
    prev_margin = get(prev, "net_profit") / get(prev, "turnover") * 100
    st.metric("Net Margin", f"{margin:.1f}%", f"{margin - prev_margin:+.1f}pp")
with cols[3]:
    st.metric("Staff Costs", f"\u00a3{get(latest,'staff_costs')/1e6:.1f}M", f"{staff_chg:+.0f}%")
with cols[4]:
    st.metric("Dividends", f"\u00a3{get(latest,'dividends_paid')/1e3:.0f}K")
with cols[5]:
    st.metric("Net Assets", f"\u00a3{get(latest,'net_assets')/1e6:.1f}M")

st.caption(f"Year ending {year_label(latest)}. Change vs prior year.")
st.markdown("")


# ─────────────────────────────────────────────
# CHART 1: Revenue breakdown — where the money goes
# ─────────────────────────────────────────────
st.subheader("Revenue Breakdown")

turnover = get(latest, "turnover")
staff = get(latest, "staff_costs")
admin = get(latest, "admin_expenses")
tax_paid = get(latest, "tax")
dividends_latest = get(latest, "dividends_paid")
other_costs = get(latest, "cost_of_sales") - staff
retained = get(latest, "net_profit") - dividends_latest

labels = ["Staff Costs", "Other Cost of Sales", "Administration", "Tax", "Dividends", "Retained Profit"]
values = [staff, other_costs, admin, tax_paid, dividends_latest, retained]
colors = [EMERALD, AMBER, SLATE, STONE, ROSE, VIOLET]

fig_pie = go.Figure(go.Pie(
    labels=labels,
    values=values,
    hole=0.45,
    marker=dict(colors=colors),
    textinfo="label+percent",
    textposition="outside",
    textfont=dict(size=12),
    sort=False,
))
fig_pie.update_layout(
    height=400,
    margin=dict(t=10, b=10, l=10, r=10),
    showlegend=False,
    annotations=[dict(
        text=f"<b>\u00a3{turnover/1e6:.1f}M</b><br>revenue",
        x=0.5, y=0.5, font_size=15, showarrow=False,
    )],
)

col_pie, col_summary = st.columns([3, 2])
with col_pie:
    st.plotly_chart(fig_pie, use_container_width=True)
with col_summary:
    st.markdown(f"**{year_label(latest)}**")
    for lbl, val, col in zip(labels, values, colors):
        pct = val / turnover * 100
        st.markdown(
            f"<span style='color:{col}; font-weight:600;'>\u25CF</span> "
            f"{lbl}: \u00a3{val/1e6:.2f}M ({pct:.0f}%)",
            unsafe_allow_html=True,
        )
    st.markdown("")
    st.markdown(
        f"Staff costs represent **{staff/turnover*100:.0f}%** of revenue. "
        f"Shareholders received **\u00a3{dividends_latest/1e3:.0f}K** in dividends."
    )


# ─────────────────────────────────────────────
# CHART 2: Revenue & Profit over time
# ─────────────────────────────────────────────
st.markdown("---")
st.subheader("Revenue & Profitability")

fig_rev = make_subplots(specs=[[{"secondary_y": True}]])

fig_rev.add_trace(go.Bar(
    name="Revenue",
    x=FULL_LABELS,
    y=[get(y, "turnover") for y in FULL_YEARS],
    marker_color=BLUE,
    opacity=0.8,
), secondary_y=False)

fig_rev.add_trace(go.Bar(
    name="Net Profit",
    x=FULL_LABELS,
    y=[get(y, "net_profit") for y in FULL_YEARS],
    marker_color=VIOLET,
    opacity=0.8,
), secondary_y=False)

margins = [get(y, "net_profit") / get(y, "turnover") * 100 for y in FULL_YEARS]
fig_rev.add_trace(go.Scatter(
    name="Net Margin",
    x=FULL_LABELS,
    y=margins,
    mode="lines+markers+text",
    text=[f"{m:.1f}%" for m in margins],
    textposition="top center",
    textfont=dict(size=11),
    line=dict(color=ROSE, width=2),
    marker=dict(size=7),
), secondary_y=True)

fig_rev.update_layout(
    barmode="group",
    height=400,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    margin=dict(t=30, b=40),
)
fig_rev.update_yaxes(title_text="\u00a3", secondary_y=False)
fig_rev.update_yaxes(title_text="Net Margin %", secondary_y=True, range=[0, 30])

st.plotly_chart(fig_rev, use_container_width=True)


# ─────────────────────────────────────────────
# CHART 3: Cost structure — staff, dividends, director pay
# ─────────────────────────────────────────────
st.markdown("---")
st.subheader("Cost Structure & Distributions")

fig_cost = make_subplots(
    rows=1, cols=2,
    subplot_titles=("Staff Costs & Wages", "Shareholder Distributions"),
    horizontal_spacing=0.12,
)

# Left: staff costs
fig_cost.add_trace(go.Bar(
    name="Total Staff Costs",
    x=FULL_LABELS,
    y=[get(y, "staff_costs") for y in FULL_YEARS],
    marker_color=EMERALD,
    text=[f"\u00a3{get(y,'staff_costs')/1e6:.1f}M" for y in FULL_YEARS],
    textposition="outside",
    textfont=dict(size=10),
), row=1, col=1)

fig_cost.add_trace(go.Bar(
    name="Wages & Salaries",
    x=FULL_LABELS,
    y=[get(y, "wages") for y in FULL_YEARS],
    marker_color=CYAN,
    opacity=0.6,
), row=1, col=1)

# Right: dividends + director pay
fig_cost.add_trace(go.Bar(
    name="Dividends",
    x=FULL_LABELS,
    y=[get(y, "dividends_paid") for y in FULL_YEARS],
    marker_color=ROSE,
    text=[f"\u00a3{get(y,'dividends_paid')/1e3:.0f}K" for y in FULL_YEARS],
    textposition="outside",
    textfont=dict(size=10),
), row=1, col=2)

fig_cost.add_trace(go.Bar(
    name="Director Remuneration",
    x=FULL_LABELS,
    y=[get(y, "director_remuneration") for y in FULL_YEARS],
    marker_color=AMBER,
    text=[f"\u00a3{get(y,'director_remuneration')/1e3:.0f}K" for y in FULL_YEARS],
    textposition="outside",
    textfont=dict(size=10),
), row=1, col=2)

fig_cost.update_layout(
    barmode="group",
    height=400,
    legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="center", x=0.5),
    margin=dict(t=60, b=40),
    showlegend=True,
)
fig_cost.update_yaxes(title_text="\u00a3", row=1, col=1)
fig_cost.update_yaxes(title_text="\u00a3", row=1, col=2)

st.plotly_chart(fig_cost, use_container_width=True)

# Workforce metrics
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("Avg Employees", f"{int(get(latest, 'avg_employees'))}")
with c2:
    avg_wage = get(latest, "wages") / get(latest, "avg_employees")
    st.metric("Avg Wage", f"\u00a3{avg_wage:,.0f}/yr")
with c3:
    staff_pct = get(latest, "staff_costs") / get(latest, "turnover") * 100
    st.metric("Staff % of Revenue", f"{staff_pct:.0f}%")
with c4:
    total_divs = sum(get(y, "dividends_paid") for y in ALL_YEARS)
    st.metric("Total Dividends (all years)", f"\u00a3{total_divs/1e6:.1f}M")


# ─────────────────────────────────────────────
# CHART 4: Balance sheet — asset growth
# ─────────────────────────────────────────────
st.markdown("---")
st.subheader("Balance Sheet")

fig_bs = make_subplots(specs=[[{"secondary_y": True}]])

fig_bs.add_trace(go.Bar(
    name="Fixed Assets",
    x=ALL_LABELS,
    y=[get(y, "fixed_assets") for y in ALL_YEARS],
    marker_color=BLUE,
    opacity=0.7,
), secondary_y=False)

fig_bs.add_trace(go.Bar(
    name="Current Assets",
    x=ALL_LABELS,
    y=[get(y, "current_assets") for y in ALL_YEARS],
    marker_color=CYAN,
    opacity=0.7,
), secondary_y=False)

fig_bs.add_trace(go.Bar(
    name="Creditors (< 1yr)",
    x=ALL_LABELS,
    y=[-get(y, "creditors_within_year") for y in ALL_YEARS],
    marker_color=AMBER,
    opacity=0.7,
), secondary_y=False)

fig_bs.add_trace(go.Scatter(
    name="Net Assets",
    x=ALL_LABELS,
    y=[get(y, "net_assets") for y in ALL_YEARS],
    mode="lines+markers",
    line=dict(color=VIOLET, width=3),
    marker=dict(size=8),
), secondary_y=False)

fig_bs.add_trace(go.Scatter(
    name="Cash",
    x=ALL_LABELS,
    y=[get(y, "cash") for y in ALL_YEARS],
    mode="lines+markers",
    line=dict(color=EMERALD, width=2, dash="dash"),
    marker=dict(size=6),
), secondary_y=False)

fig_bs.update_layout(
    barmode="relative",
    height=420,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    margin=dict(t=30, b=40),
)
fig_bs.update_yaxes(title_text="\u00a3")

st.plotly_chart(fig_bs, use_container_width=True)


# ─────────────────────────────────────────────
# CHART 5: Employees & revenue per head
# ─────────────────────────────────────────────
st.markdown("---")
st.subheader("Workforce & Productivity")

fig_emp = make_subplots(specs=[[{"secondary_y": True}]])

fig_emp.add_trace(go.Bar(
    name="Employees",
    x=ALL_LABELS,
    y=[get(y, "avg_employees") for y in ALL_YEARS],
    marker_color=BLUE,
    opacity=0.6,
), secondary_y=False)

rev_per_head = []
for y in ALL_YEARS:
    t, e = get(y, "turnover"), get(y, "avg_employees")
    rev_per_head.append(t / e if t and e else None)

fig_emp.add_trace(go.Scatter(
    name="Revenue per Employee",
    x=ALL_LABELS,
    y=rev_per_head,
    mode="lines+markers+text",
    text=[f"\u00a3{v/1e3:.0f}K" if v else "" for v in rev_per_head],
    textposition="top center",
    textfont=dict(size=11),
    line=dict(color=ROSE, width=2),
    marker=dict(size=7),
), secondary_y=True)

profit_per_head = []
for y in ALL_YEARS:
    p, e = get(y, "net_profit"), get(y, "avg_employees")
    profit_per_head.append(p / e if p and e else None)

fig_emp.add_trace(go.Scatter(
    name="Profit per Employee",
    x=ALL_LABELS,
    y=profit_per_head,
    mode="lines+markers+text",
    text=[f"\u00a3{v/1e3:.0f}K" if v else "" for v in profit_per_head],
    textposition="bottom center",
    textfont=dict(size=11),
    line=dict(color=VIOLET, width=2, dash="dash"),
    marker=dict(size=7),
), secondary_y=True)

fig_emp.update_layout(
    height=400,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    margin=dict(t=30, b=40),
)
fig_emp.update_yaxes(title_text="Headcount", secondary_y=False)
fig_emp.update_yaxes(title_text="\u00a3 per Employee", secondary_y=True)

st.plotly_chart(fig_emp, use_container_width=True)


# ─────────────────────────────────────────────
# KEY RATIOS TABLE
# ─────────────────────────────────────────────
st.markdown("---")
st.subheader("Key Ratios")

ratio_rows = []
for yr, lbl in zip(FULL_YEARS, FULL_LABELS):
    d = financials[yr]
    t = d.get("turnover", 0)
    ratio_rows.append({
        "Year": lbl,
        "Gross Margin": f"{d.get('gross_profit',0)/t*100:.1f}%" if t else "",
        "Net Margin": f"{d.get('net_profit',0)/t*100:.1f}%" if t else "",
        "Staff / Revenue": f"{d.get('staff_costs',0)/t*100:.0f}%" if t else "",
        "Dividends / Net Profit": (
            f"{d.get('dividends_paid',0)/d['net_profit']*100:.0f}%"
            if d.get("net_profit") else ""
        ),
        "Current Ratio": (
            f"{d.get('current_assets',0)/d['creditors_within_year']:.1f}x"
            if d.get("creditors_within_year") else ""
        ),
    })

st.dataframe(pd.DataFrame(ratio_rows), use_container_width=True, hide_index=True)


# ─────────────────────────────────────────────
# FULL DATA TABLE
# ─────────────────────────────────────────────
st.markdown("---")
with st.expander("Full financial data"):
    fields = [
        ("turnover", "Turnover"),
        ("cost_of_sales", "Cost of Sales"),
        ("gross_profit", "Gross Profit"),
        ("admin_expenses", "Admin Expenses"),
        ("operating_profit", "Operating Profit"),
        ("profit_before_tax", "Profit Before Tax"),
        ("tax", "Tax"),
        ("net_profit", "Net Profit"),
        ("dividends_paid", "Dividends Paid"),
        ("fixed_assets", "Fixed Assets"),
        ("current_assets", "Current Assets"),
        ("cash", "Cash"),
        ("creditors_within_year", "Creditors (< 1yr)"),
        ("net_assets", "Net Assets"),
        ("staff_costs", "Staff Costs"),
        ("wages", "Wages & Salaries"),
        ("avg_employees", "Avg Employees"),
        ("director_remuneration", "Director Remuneration"),
    ]

    table = {}
    for yr, lbl in zip(ALL_YEARS, ALL_LABELS):
        col = {}
        for key, label in fields:
            val = get(yr, key, None)
            if val is None:
                col[label] = ""
            elif key == "avg_employees":
                col[label] = f"{int(val)}"
            else:
                col[label] = f"\u00a3{val:,.0f}"
        table[lbl] = col

    st.dataframe(pd.DataFrame(table), use_container_width=True, height=680)


# ─────────────────────────────────────────────
# COMPANY INFO (collapsed)
# ─────────────────────────────────────────────
with st.expander("Company details & officers"):
    addr = profile.get("registered_office_address", {})
    address_parts = [addr.get("address_line_1", ""), addr.get("address_line_2", ""),
                     addr.get("locality", ""), addr.get("postal_code", "")]

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**Status:** {profile.get('company_status', '').title()}")
        st.markdown(f"**Address:** {', '.join(p for p in address_parts if p)}")
        st.markdown(f"**Incorporated:** {profile.get('date_of_creation', 'N/A')}")
    with c2:
        st.markdown(f"**Type:** {profile.get('type', '').replace('-', ' ').title()}")
        st.markdown(f"**Has Charges:** {'Yes' if profile.get('has_charges') else 'No'}")

    st.markdown("**Officers**")
    officer_rows = []
    for o in officers.get("items", []):
        officer_rows.append({
            "Name": o.get("name", ""),
            "Role": o.get("officer_role", "").replace("-", " ").title(),
            "Appointed": o.get("appointed_on", ""),
            "Status": "Resigned" if o.get("resigned_on") else "Active",
        })
    st.dataframe(pd.DataFrame(officer_rows), use_container_width=True, hide_index=True)

    st.markdown("**Persons with Significant Control**")
    psc_rows = []
    for p in psc.get("items", []):
        natures = p.get("natures_of_control", [])
        psc_rows.append({
            "Name": p.get("name", ""),
            "Control": ", ".join(n.replace("-", " ") for n in natures),
            "Status": "Ceased" if p.get("ceased_on") else "Active",
        })
    st.dataframe(pd.DataFrame(psc_rows), use_container_width=True, hide_index=True)

st.caption("Source: Companies House public filings. Financial data extracted from iXBRL accounts.")
