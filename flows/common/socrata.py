"""Cliente mínimo para la API SODA (Socrata) de datos.gov.co.

Descarga por páginas con `$limit`/`$offset` ordenando por `:id` (orden estable),
reintenta ante errores temporales (429, 5xx) y usa el App Token si existe.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator

from flows.common.logging import get_logger

log = get_logger(__name__)

RETRY_STATUS = {429, 500, 502, 503, 504}


def build_url(domain: str, dataset: str, params: dict[str, str]) -> str:
    return f"https://{domain}/resource/{dataset}.json?{urllib.parse.urlencode(params)}"


def get_json(url: str, app_token: str = "", retries: int = 6, timeout: int = 300) -> list[dict]:
    headers = {"User-Agent": "diplomado-secop/1.0", "Accept": "application/json"}
    if app_token:
        headers["X-App-Token"] = app_token
    wait = 10
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRY_STATUS or attempt == retries:
                raise
            log.warning("HTTP %s (intento %d/%d); reintento en %ds", exc.code, attempt, retries, wait)
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == retries:
                raise
            log.warning("%s (intento %d/%d); reintento en %ds", exc, attempt, retries, wait)
        time.sleep(wait)
        wait = min(wait * 2, 120)
    return []


def iter_pages(
    domain: str,
    dataset: str,
    select: list[str] | None,
    where: str,
    page_size: int = 50000,
    app_token: str = "",
    pause: float = 2.0,
) -> Iterator[list[dict]]:
    """Itera páginas de resultados hasta que la API devuelve una página vacía."""
    offset = 0
    while True:
        params = {"$where": where, "$limit": str(page_size), "$offset": str(offset),
                  "$order": ":id"}
        if select:
            params["$select"] = ",".join(select)
        page = get_json(build_url(domain, dataset, params), app_token=app_token)
        if not page:
            return
        yield page
        offset += len(page)
        if len(page) < page_size:
            return
        time.sleep(pause)
