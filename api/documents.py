import time
from pathlib import Path

import requests

from config import API_KEY, CACHE_DIR, DOCUMENT_API_URL
from api.client import CompaniesHouseClient


CACHE_MAX_AGE = 24 * 60 * 60  # 24 hours


def get_accounts_filings(company_number):
    """Return accounts filings sorted by date (newest first)."""
    client = CompaniesHouseClient()
    history = client.get_filing_history(company_number, category="accounts")
    items = history.get("items", [])
    items.sort(key=lambda x: x.get("date", ""), reverse=True)
    return items


def download_ixbrl(document_metadata_url):
    """Download iXBRL content from a filing's document metadata link.

    Returns the HTML string, or None if no xhtml resource is available.
    """
    session = requests.Session()
    session.auth = (API_KEY, "")

    # Step 1: Get document metadata (URL may be full or relative path)
    if document_metadata_url.startswith("http"):
        meta_url = document_metadata_url
    else:
        meta_url = f"https://document-api.company-information.service.gov.uk{document_metadata_url}"
    resp = session.get(meta_url)
    resp.raise_for_status()
    meta = resp.json()

    resources = meta.get("resources", {})
    if "application/xhtml+xml" not in resources:
        return None  # Paper-filed or PDF-only

    # Step 2: Download the xhtml content
    # The document link may already end with /content
    doc_url = meta.get("links", {}).get("document", "")
    if not doc_url:
        return None

    content_url = doc_url if doc_url.endswith("/content") else f"{doc_url}/content"
    resp = session.get(
        content_url,
        headers={"Accept": "application/xhtml+xml"},
        allow_redirects=True,
    )
    resp.raise_for_status()
    return resp.text


def _cache_path(company_number, filing_date):
    return CACHE_DIR / f"{company_number}_{filing_date}.html"


def _cache_is_fresh(path):
    if not path.exists():
        return False
    age = time.time() - path.stat().st_mtime
    return age < CACHE_MAX_AGE


def download_all_accounts(company_number):
    """Download all available iXBRL filings for a company.

    Returns a list of dicts: {date, description, path} for successfully
    downloaded filings.
    """
    filings = get_accounts_filings(company_number)
    results = []

    for filing in filings:
        date = filing.get("date", "unknown")
        desc = filing.get("description", "")
        doc_link = filing.get("links", {}).get("document_metadata")

        if not doc_link:
            continue

        cache = _cache_path(company_number, date)

        if _cache_is_fresh(cache):
            results.append({"date": date, "description": desc, "path": cache})
            continue

        try:
            html = download_ixbrl(doc_link)
        except Exception:
            continue

        if html is None:
            continue

        cache.write_text(html, encoding="utf-8")
        results.append({"date": date, "description": desc, "path": cache})

    return results
