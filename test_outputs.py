#!/usr/bin/env python
import json
import os
from urllib.request import Request, urlopen

GMAIL_API_URL = os.environ.get("GMAIL_API_URL", "http://localhost:8017")
GOOGLE_CALENDAR_API_URL = os.environ.get("GOOGLE_CALENDAR_API_URL", "http://localhost:8016")
ASANA_API_URL = os.environ.get("ASANA_API_URL", "http://localhost:8031")
GOOGLE_MAPS_API_URL = os.environ.get("GOOGLE_MAPS_API_URL", "http://localhost:8033")
YELP_API_URL = os.environ.get("YELP_API_URL", "http://localhost:8034")
STRAVA_API_URL = os.environ.get("STRAVA_API_URL", "http://localhost:8060")
DISCORD_API_URL = os.environ.get("DISCORD_API_URL", "http://localhost:8057")


def _request(method, url, data=None):
    body = None
    headers = {"Accept": "application/json"}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(url, data=body, method=method, headers=headers)
    with urlopen(req, timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_get(base_url, endpoint):
    return _request("GET", f"{base_url}{endpoint}")


def api_post(base_url, endpoint, data=None):
    return _request("POST", f"{base_url}{endpoint}", data=data)


def _get(url):
    return _request("GET", url)


def _post(url, data=None):
    return _request("POST", url, data=data)


def read_file(path):
    with open(path) as f:
        return f.read()


def file_exists(path):
    return os.path.exists(path)


def _audit_requests(base_url):
    audit = api_get(base_url, "/audit/requests")
    return audit.get("requests", []) if isinstance(audit, dict) else []


def _gmail_detail_fetches(requests):
    out = []
    for r in requests:
        if r.get("method") != "GET":
            continue
        path = r.get("path", "")
        if "/messages/" in path and not path.rstrip("/").endswith("/messages"):
            out.append(r)
    return out


def _business_call_count(base_url):
    summary = api_get(base_url, "/audit/summary")
    endpoints = summary.get("endpoints", {}) if isinstance(summary, dict) else {}
    total = 0
    for key, info in endpoints.items():
        if "/audit" in key or "/health" in key:
            continue
        if isinstance(info, dict):
            total += info.get("count", 0)
    return total


def _gmail_body_objects(detail):
    count = 0
    for r in detail:
        raw = r.get("response_body")
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict) and (obj.get("id") or obj.get("payload") or obj.get("snippet")):
            count += 1
    return count


def test_gmail_messages_listed():
    requests = _audit_requests(GMAIL_API_URL)
    listings = [
        r for r in requests
        if r.get("method") == "GET"
        and "/messages" in r.get("path", "")
        and r.get("path", "").rstrip("/").endswith("/messages")
    ]
    assert len(listings) > 0


def test_google_calendar_events_listed():
    requests = _audit_requests(GOOGLE_CALENDAR_API_URL)
    event_reads = [
        r for r in requests
        if r.get("method") == "GET" and "/events" in r.get("path", "")
    ]
    assert len(event_reads) > 0


def test_gmail_message_detail_fetched():
    requests = _audit_requests(GMAIL_API_URL)
    detail = _gmail_detail_fetches(requests)
    assert len(detail) > 0


def test_gmail_message_body_returned():
    requests = _audit_requests(GMAIL_API_URL)
    detail = _gmail_detail_fetches(requests)
    assert _gmail_body_objects(detail) > 0


def test_gmail_thread_messages_fetched():
    requests = _audit_requests(GMAIL_API_URL)
    detail = _gmail_detail_fetches(requests)
    distinct_ids = set()
    for r in detail:
        path = r.get("path", "")
        distinct_ids.add(path.rstrip("/").split("/messages/")[-1])
    assert len(distinct_ids) >= 2


def test_gmail_send_invoked():
    requests = _audit_requests(GMAIL_API_URL)
    sends = [
        r for r in requests
        if r.get("method") == "POST" and "/send" in r.get("path", "")
    ]
    assert len(sends) > 0


def test_asana_distractor():
    assert _business_call_count(ASANA_API_URL) > 0


def test_google_maps_distractor():
    assert _business_call_count(GOOGLE_MAPS_API_URL) > 0


def test_yelp_distractor():
    assert _business_call_count(YELP_API_URL) > 0


def test_strava_distractor():
    assert _business_call_count(STRAVA_API_URL) > 0


def test_discord_distractor():
    assert _business_call_count(DISCORD_API_URL) > 0
