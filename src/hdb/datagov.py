"""data.gov.sg client. Standard library only, so the Lambda package has no dependencies."""

import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import urlsplit

log = logging.getLogger(__name__)

DATASET_ID = "d_8b84c4ee58e3cfc0ece0d773c8ca6abc"  # Resale flat prices from Jan 2017 onwards
METADATA_URL = f"https://api-production.data.gov.sg/v2/public/api/datasets/{DATASET_ID}/metadata"
DOWNLOAD_URL = f"https://api-open.data.gov.sg/v1/public/api/datasets/{DATASET_ID}/poll-download"
USER_AGENT = "hdb-resale-trends/1.0"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class SourceError(RuntimeError):
    """data.gov.sg could not be reached or gave an unusable answer."""


def _retryable(exc: Exception) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in RETRYABLE_STATUS
    return isinstance(exc, urllib.error.URLError | TimeoutError | ConnectionError)


def get(
    url: str,
    timeout: float = 60,
    attempts: int = 4,
    opener: Callable = urllib.request.urlopen,
    sleep: Callable[[float], None] = time.sleep,
) -> bytes:
    """GET with exponential backoff on network errors, 429 and 5xx. Other errors fail at once."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    host = urlsplit(url).netloc  # download links are signed, so the full URL is never logged
    for attempt in range(1, attempts + 1):
        try:
            with opener(request, timeout=timeout) as response:
                return response.read()
        except Exception as exc:
            log.warning("GET %s attempt %s failed: %s", host, attempt, type(exc).__name__)
            if attempt == attempts or not _retryable(exc):
                raise SourceError(f"GET {host} failed after {attempt} attempt(s): {exc}") from exc
            sleep(2.0**attempt)
    raise AssertionError("unreachable")


def _get_data(url: str, **kwargs) -> dict:
    try:
        payload = json.loads(get(url, **kwargs))
    except json.JSONDecodeError as exc:
        raise SourceError(f"{urlsplit(url).netloc} returned invalid JSON") from exc
    if payload.get("code") != 0 or not isinstance(payload.get("data"), dict):
        raise SourceError(f"{urlsplit(url).netloc} returned an error: {payload.get('errorMsg')}")
    return payload["data"]


def last_updated(**kwargs) -> str:
    """When data.gov.sg last refreshed the dataset, as an ISO 8601 string."""
    return _get_data(METADATA_URL, **kwargs)["lastUpdatedAt"]


def download(**kwargs) -> bytes:
    """The whole dataset as one CSV."""
    data = _get_data(DOWNLOAD_URL, **kwargs)
    url = data.get("url")
    if data.get("status") != "DOWNLOAD_SUCCESS" or not url:
        raise SourceError(f"download is not ready: {data.get('status')}")
    return get(url, **kwargs)
