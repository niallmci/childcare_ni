import requests
from config import API_KEY, API_BASE_URL


class CompaniesHouseClient:
    def __init__(self, api_key=None):
        self.api_key = api_key or API_KEY
        self.base_url = API_BASE_URL
        self.session = requests.Session()
        self.session.auth = (self.api_key, "")

    def _get(self, endpoint, params=None):
        url = f"{self.base_url}{endpoint}"
        resp = self.session.get(url, params=params)
        if resp.status_code == 401:
            raise PermissionError(
                "Companies House API returned 401 — check your API key."
            )
        resp.raise_for_status()
        return resp.json()

    def get_company_profile(self, number):
        return self._get(f"/company/{number}")

    def get_officers(self, number):
        return self._get(f"/company/{number}/officers")

    def get_psc(self, number):
        return self._get(f"/company/{number}/persons-with-significant-control")

    def get_filing_history(self, number, category=None):
        params = {"items_per_page": 100}
        if category:
            params["category"] = category
        return self._get(f"/company/{number}/filing-history", params=params)

    def check_connection(self):
        """Return True if the API key works."""
        try:
            self._get(f"/company/NI028756")
            return True
        except Exception:
            return False
