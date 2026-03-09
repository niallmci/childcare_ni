import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def _fmt_currency(val):
    if val is None:
        return "N/A"
    if abs(val) >= 1_000_000:
        return f"\u00a3{val / 1_000_000:.1f}M"
    if abs(val) >= 1_000:
        return f"\u00a3{val / 1_000:.0f}K"
    return f"\u00a3{val:,.0f}"


def _fmt_pct(val):
    if val is None:
        return "N/A"
    return f"{val:.1f}%"


def render(financials):
    """Render the financial trends page."""

    if not financials:
        st.warning("No financial data available. iXBRL filings may not have been found.")
        return

    # Sort years chronologically
    years = sorted(financials.keys())
    data = {yr: financials[yr] for yr in years}

    # --- Revenue & Profit Chart ---
    st.subheader("Revenue & Profit Trends")

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Turnover",
        x=years,
        y=[data[y].get("turnover", 0) for y in years],
        marker_color="#2196F3",
    ))
    fig.add_trace(go.Bar(
        name="Cost of Sales",
        x=years,
        y=[data[y].get("cost_of_sales", 0) for y in years],
        marker_color="#FF9800",
    ))
    fig.add_trace(go.Bar(
        name="Gross Profit",
        x=years,
        y=[data[y].get("gross_profit", 0) for y in years],
        marker_color="#4CAF50",
    ))
    fig.add_trace(go.Bar(
        name="Net Profit",
        x=years,
        y=[data[y].get("net_profit", 0) for y in years],
        marker_color="#9C27B0",
    ))
    fig.update_layout(
        barmode="group",
        yaxis_title="Amount (\u00a3)",
        xaxis_title="Year Ending",
        height=450,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True)

    # --- Staff Costs vs Turnover ---
    st.subheader("Staff Costs vs Turnover")
    fig2 = go.Figure()
    fig2.add_trace(go.Bar(
        name="Turnover",
        x=years,
        y=[data[y].get("turnover", 0) for y in years],
        marker_color="#2196F3",
    ))
    fig2.add_trace(go.Bar(
        name="Staff Costs",
        x=years,
        y=[data[y].get("staff_costs", 0) for y in years],
        marker_color="#F44336",
    ))
    fig2.add_trace(go.Bar(
        name="Director Remuneration",
        x=years,
        y=[data[y].get("director_remuneration", 0) for y in years],
        marker_color="#E91E63",
    ))
    fig2.update_layout(
        barmode="group",
        yaxis_title="Amount (\u00a3)",
        xaxis_title="Year Ending",
        height=400,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig2, use_container_width=True)

    # --- Balance Sheet Chart ---
    st.subheader("Balance Sheet")
    fig3 = make_subplots(specs=[[{"secondary_y": True}]])
    fig3.add_trace(go.Bar(
        name="Fixed Assets",
        x=years,
        y=[data[y].get("fixed_assets", 0) for y in years],
        marker_color="#3F51B5",
    ), secondary_y=False)
    fig3.add_trace(go.Bar(
        name="Current Assets",
        x=years,
        y=[data[y].get("current_assets", 0) for y in years],
        marker_color="#00BCD4",
    ), secondary_y=False)
    fig3.add_trace(go.Bar(
        name="Creditors (<1yr)",
        x=years,
        y=[data[y].get("creditors_within_year", 0) for y in years],
        marker_color="#FF5722",
    ), secondary_y=False)
    fig3.add_trace(go.Scatter(
        name="Net Assets",
        x=years,
        y=[data[y].get("net_assets", 0) for y in years],
        mode="lines+markers",
        line=dict(color="#4CAF50", width=3),
        marker=dict(size=8),
    ), secondary_y=True)
    fig3.update_layout(
        barmode="group",
        height=450,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig3.update_yaxes(title_text="Amount (\u00a3)", secondary_y=False)
    fig3.update_yaxes(title_text="Net Assets (\u00a3)", secondary_y=True)
    st.plotly_chart(fig3, use_container_width=True)

    # --- Key Ratios ---
    st.subheader("Key Ratios")

    ratio_rows = []
    for yr in years:
        d = data[yr]
        turnover = d.get("turnover")
        gross = d.get("gross_profit")
        net = d.get("net_profit")
        staff = d.get("staff_costs")
        current_a = d.get("current_assets")
        creditors = d.get("creditors_within_year")
        director_rem = d.get("director_remuneration")

        gross_margin = (gross / turnover * 100) if turnover and gross else None
        net_margin = (net / turnover * 100) if turnover and net else None
        staff_pct = (staff / turnover * 100) if turnover and staff else None
        current_ratio = (current_a / abs(creditors)) if creditors and current_a else None
        director_pct = (director_rem / turnover * 100) if turnover and director_rem else None

        ratio_rows.append({
            "Year": yr,
            "Gross Margin": _fmt_pct(gross_margin),
            "Net Margin": _fmt_pct(net_margin),
            "Staff % of Turnover": _fmt_pct(staff_pct),
            "Director Pay % of Turnover": _fmt_pct(director_pct),
            "Current Ratio": f"{current_ratio:.2f}" if current_ratio else "N/A",
        })

    if ratio_rows:
        st.dataframe(
            pd.DataFrame(ratio_rows),
            use_container_width=True,
            hide_index=True,
        )

    # --- Full Data Table ---
    st.subheader("Full Financial Data")

    fields = [
        "turnover", "cost_of_sales", "gross_profit", "admin_expenses",
        "operating_profit", "profit_before_tax", "tax", "net_profit",
        "fixed_assets", "current_assets", "cash", "creditors_within_year",
        "net_assets", "staff_costs", "wages", "avg_employees",
        "director_remuneration", "dividends_paid",
    ]

    table_data = {}
    for yr in years:
        col = {}
        for f in fields:
            val = data[yr].get(f)
            if f == "avg_employees":
                col[f] = f"{int(val)}" if val else ""
            elif val is not None:
                col[f] = f"\u00a3{val:,.0f}"
            else:
                col[f] = ""
        table_data[yr] = col

    df = pd.DataFrame(table_data)
    df.index = [f.replace("_", " ").title() for f in fields]
    df.index.name = "Metric"
    st.dataframe(df, use_container_width=True)
