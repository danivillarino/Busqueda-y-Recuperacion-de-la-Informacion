from typing import Any, Dict, Iterable, Mapping, Optional
from urllib.parse import quote

import requests

from app.config import REQUEST_TIMEOUT, SOLR_BASE_URL


def repair_mojibake(value: Any) -> Any:
    if isinstance(value, str):
        repaired = value
        for _ in range(3):
            if not any(marker in repaired for marker in ("Ã", "Â", "â")):
                break
            try:
                candidate = repaired.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                break
            if candidate == repaired:
                break
            repaired = candidate
        return repaired
    if isinstance(value, list):
        return [repair_mojibake(item) for item in value]
    if isinstance(value, dict):
        return {key: repair_mojibake(item) for key, item in value.items()}
    return value


class SolrClient:
    def __init__(self, base_url: str = SOLR_BASE_URL, timeout: float = REQUEST_TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def execute_query(self, params: Mapping[str, Any]) -> Dict[str, Any]:
        response = requests.get(
            f"{self.base_url}/select",
            params=dict(params),
            timeout=self.timeout,
        )
        response.raise_for_status()
        return repair_mojibake(response.json())

    def execute_handler(self, handler: str, params: Mapping[str, Any]) -> Dict[str, Any]:
        if not handler or "/" in handler:
            raise ValueError("El handler de Solr debe ser un nombre simple")
        response = requests.get(
            f"{self.base_url}/{quote(handler, safe='')}",
            params=dict(params),
            timeout=self.timeout,
        )
        response.raise_for_status()
        return repair_mojibake(response.json())

    def add_documents(self, documents: Iterable[Dict[str, Any]]) -> bool:
        payload = list(documents)
        if not payload:
            return True

        response = requests.post(
            f"{self.base_url}/update",
            params={"commit": "true"},
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return True


_solr_client: Optional[SolrClient] = None


def get_solr_client() -> SolrClient:
    global _solr_client
    if _solr_client is None:
        _solr_client = SolrClient()
    return _solr_client


def execute_query(params: Dict[str, Any]) -> Dict[str, Any]:
    return get_solr_client().execute_query(params)


def execute_handler(handler: str, params: Dict[str, Any]) -> Dict[str, Any]:
    return get_solr_client().execute_handler(handler, params)


def add_documents(documents: Iterable[Dict[str, Any]]) -> bool:
    return get_solr_client().add_documents(documents)


def check_solr_connection() -> Dict[str, Any]:
    try:
        execute_query({"q": "*:*", "rows": 0})
        return {"ok": True, "url": SOLR_BASE_URL}
    except requests.RequestException as exc:
        return {"ok": False, "url": SOLR_BASE_URL, "error": str(exc)}
