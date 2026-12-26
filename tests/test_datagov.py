import io
import json
import urllib.error

import pytest

from hdb import datagov


class Opener:
    """Stands in for urlopen: returns or raises each scripted answer in turn."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.urls = []

    def __call__(self, request, timeout):
        self.urls.append(request.full_url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(answer)


def http_error(code):
    return urllib.error.HTTPError("https://example.test", code, "error", {}, None)


def ok(data):
    return json.dumps({"code": 0, "data": data, "errorMsg": ""}).encode()


def test_retries_rate_limits_then_succeeds():
    waits = []
    opener = Opener(http_error(429), http_error(503), b"body")
    assert datagov.get("https://example.test/x", opener=opener, sleep=waits.append) == b"body"
    assert waits == [2.0, 4.0]


def test_client_errors_are_not_retried():
    opener = Opener(http_error(404))
    with pytest.raises(datagov.SourceError, match="after 1 attempt"):
        datagov.get("https://example.test/x", opener=opener, sleep=lambda _: None)


def test_gives_up_after_the_last_attempt():
    opener = Opener(*[TimeoutError()] * 4)
    with pytest.raises(datagov.SourceError, match="after 4 attempt"):
        datagov.get("https://example.test/x", opener=opener, sleep=lambda _: None)


def test_download_follows_the_link():
    opener = Opener(ok({"status": "DOWNLOAD_SUCCESS", "url": "https://files.test/a.csv?sig=1"}), b"month\n")
    assert datagov.download(opener=opener) == b"month\n"
    assert opener.urls == [datagov.DOWNLOAD_URL, "https://files.test/a.csv?sig=1"]


def test_download_that_is_not_ready_fails():
    with pytest.raises(datagov.SourceError, match="not ready"):
        datagov.download(opener=Opener(ok({"status": "DOWNLOAD_PENDING"})))


def test_api_error_payload_fails():
    with pytest.raises(datagov.SourceError, match="returned an error"):
        datagov.last_updated(opener=Opener(json.dumps({"code": 24, "errorMsg": "limit"}).encode()))
