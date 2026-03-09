from pathlib import Path
from collections import defaultdict

from ixbrlparse import IXBRL


TAG_MAP = {
    "TurnoverRevenue": "turnover",
    "CostSales": "cost_of_sales",
    "GrossProfitLoss": "gross_profit",
    "AdministrativeExpenses": "admin_expenses",
    "OperatingProfitLoss": "operating_profit",
    "ProfitLossOnOrdinaryActivitiesBeforeTax": "profit_before_tax",
    "TaxTaxCreditOnProfitOrLossOnOrdinaryActivities": "tax",
    "ProfitLoss": "net_profit",
    "FixedAssets": "fixed_assets",
    "CurrentAssets": "current_assets",
    "CashBankOnHand": "cash",
    "Creditors": "creditors_within_year",
    "NetAssetsLiabilities": "net_assets",
    "StaffCostsEmployeeBenefitsExpense": "staff_costs",
    "WagesSalaries": "wages",
    "AverageNumberEmployeesDuringPeriod": "avg_employees",
    "DirectorRemuneration": "director_remuneration",
    "DividendsPaid": "dividends_paid",
}

# Context IDs containing these substrings are duplicates from
# the statement of changes in equity — skip them.
_SKIP_CONTEXT_PARTS = ("RetainedEarnings", "PeriodStart")


def _is_consolidated(context_id):
    if context_id is None:
        return False
    return "Consolidated" in str(context_id)


def _should_skip_context(context_id):
    """Skip duplicate entries from equity statements and opening balances."""
    if context_id is None:
        return False
    cid = str(context_id)
    return any(part in cid for part in _SKIP_CONTEXT_PARTS)


def parse_ixbrl_file(file_path):
    """Parse an iXBRL file and return a dict of financial data keyed by year-end date.

    Returns: {
        "2025-04-30": {"turnover": 6713139.0, "net_profit": 1075540.0, ...},
        "2024-04-30": {"turnover": 5642979.0, ...},
    }
    """
    path = Path(file_path)

    try:
        doc = IXBRL.open(path)
    except Exception:
        return {}

    # Track: years[year_end][field] = (value, is_consolidated)
    years = defaultdict(dict)

    for item in doc.numeric:
        tag_name = item.name
        if tag_name not in TAG_MAP:
            continue

        field = TAG_MAP[tag_name]
        ctx = item.context
        if ctx is None:
            continue

        context_id = ctx.id or ""
        if _should_skip_context(context_id):
            continue

        val = item.value
        if val is None:
            continue
        try:
            val = float(val)
        except (ValueError, TypeError):
            continue

        # Determine the year-end date
        instant = getattr(ctx, "instant", None)
        enddate = getattr(ctx, "enddate", None)
        year_end = str(instant) if instant else (str(enddate) if enddate else None)
        if year_end is None:
            continue

        is_consol = _is_consolidated(context_id)
        existing = years[year_end].get(field)

        if existing is None:
            years[year_end][field] = (val, is_consol)
        elif is_consol and not existing[1]:
            # Replace parent-only with consolidated
            years[year_end][field] = (val, True)

    # Flatten tuples to just values
    result = {}
    for year_end, data in years.items():
        cleaned = {k: v[0] for k, v in data.items()}
        if cleaned:
            result[year_end] = cleaned

    return result


def parse_all_filings(filing_results):
    """Parse a list of downloaded filing dicts and merge into a single timeline.

    filing_results: list of {"date": ..., "path": Path} from download_all_accounts

    Returns: dict keyed by year-end date with merged financial data.
    Later filings (newer) take precedence for overlapping years.
    """
    all_data = {}

    # Process oldest first so newest overwrites
    for filing in sorted(filing_results, key=lambda x: x["date"]):
        try:
            parsed = parse_ixbrl_file(filing["path"])
        except Exception:
            continue

        for year_end, data in parsed.items():
            if year_end not in all_data:
                all_data[year_end] = {}
            all_data[year_end].update(data)

    return all_data
