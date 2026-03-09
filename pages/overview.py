import streamlit as st
import pandas as pd


def render(profile, officers_data, psc_data, financials):
    """Render the company overview page."""

    # --- Top metric cards from latest financials ---
    if financials:
        latest_year = sorted(financials.keys())[-1]
        latest = financials[latest_year]

        cols = st.columns(4)
        with cols[0]:
            turnover = latest.get("turnover")
            st.metric(
                "Turnover",
                f"\u00a3{turnover:,.0f}" if turnover else "N/A",
                help=f"Year ending {latest_year}",
            )
        with cols[1]:
            net_profit = latest.get("net_profit")
            st.metric(
                "Net Profit",
                f"\u00a3{net_profit:,.0f}" if net_profit else "N/A",
            )
        with cols[2]:
            net_assets = latest.get("net_assets")
            st.metric(
                "Net Assets",
                f"\u00a3{net_assets:,.0f}" if net_assets else "N/A",
            )
        with cols[3]:
            employees = latest.get("avg_employees")
            st.metric(
                "Employees",
                f"{int(employees)}" if employees else "N/A",
            )

    # --- Company details ---
    st.subheader("Company Details")
    addr = profile.get("registered_office_address", {})
    address_parts = [
        addr.get("address_line_1", ""),
        addr.get("address_line_2", ""),
        addr.get("locality", ""),
        addr.get("postal_code", ""),
    ]
    address_str = ", ".join(p for p in address_parts if p)

    sic = profile.get("sic_codes", [])

    detail_cols = st.columns(2)
    with detail_cols[0]:
        st.markdown(f"**Company Name:** {profile.get('company_name', 'N/A')}")
        st.markdown(f"**Company Number:** {profile.get('company_number', 'N/A')}")
        st.markdown(f"**Status:** {profile.get('company_status', 'N/A').title()}")
        st.markdown(f"**Type:** {profile.get('type', 'N/A')}")
    with detail_cols[1]:
        st.markdown(f"**Address:** {address_str}")
        st.markdown(f"**SIC Codes:** {', '.join(sic)}")
        inc_date = profile.get("date_of_creation", "N/A")
        st.markdown(f"**Incorporated:** {inc_date}")
        charges = profile.get("has_charges", False)
        st.markdown(f"**Has Charges:** {'Yes' if charges else 'No'}")

    # --- Officers ---
    st.subheader("Officers")
    officers = officers_data.get("items", [])
    if officers:
        rows = []
        for o in officers:
            resigned = o.get("resigned_on")
            rows.append({
                "Name": o.get("name", "N/A"),
                "Role": o.get("officer_role", "N/A").replace("-", " ").title(),
                "Appointed": o.get("appointed_on", "N/A"),
                "Status": "Resigned" if resigned else "Active",
                "Resigned": resigned or "",
            })
        df = pd.DataFrame(rows)
        # Show active first
        df = df.sort_values(["Status", "Appointed"], ascending=[True, False])
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No officer data available.")

    # --- PSC ---
    st.subheader("Persons with Significant Control")
    pscs = psc_data.get("items", [])
    if pscs:
        rows = []
        for p in pscs:
            ceased = p.get("ceased_on")
            natures = p.get("natures_of_control", [])
            ownership = ""
            for n in natures:
                if "ownership" in n:
                    ownership = n.replace("-", " ").replace("of shares", "").strip()
                    break
            rows.append({
                "Name": p.get("name", "N/A"),
                "Ownership": ownership or ", ".join(natures),
                "Notified": p.get("notified_on", "N/A"),
                "Status": "Ceased" if ceased else "Active",
            })
        df = pd.DataFrame(rows)
        df = df.sort_values(["Status", "Notified"], ascending=[True, False])
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No PSC data available.")
