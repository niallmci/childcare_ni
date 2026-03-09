import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("COMPANIES_HOUSE_API_KEY", "")
API_BASE_URL = "https://api.company-information.service.gov.uk"
DOCUMENT_API_URL = "https://document-api.company-information.service.gov.uk"

CACHE_DIR = Path(__file__).parent / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Default company for the PoC
DEFAULT_COMPANY_NUMBER = "NI028756"
DEFAULT_COMPANY_NAME = "Wee Care Day Nurseries Limited"

COMPANIES = {
    "NI028756": "Wee Care Day Nurseries Limited",
}
