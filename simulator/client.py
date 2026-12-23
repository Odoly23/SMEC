"""Sends readings to the real device API over HTTP, the same way a device would."""

import datetime
import json
import urllib.error
import urllib.request

MAX_BATCH = 500


class DeviceApiError(Exception):
    pass


def _request(method, url, serial, key, body=None, timeout=30):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "X-Device-Serial": serial,
            "X-Device-Key": key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise DeviceApiError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise DeviceApiError(f"Cannot reach {url}: {exc.reason}") from exc


def api_url(base_url, path):
    return base_url.rstrip("/") + path


def fetch_sensor_types(base_url, serial, key):
    data = _request("GET", api_url(base_url, "/monitoring/api/sensors/"), serial, key)
    return [sensor["sensor_type"] for sensor in data["sensors"]]


def to_payload(reading):
    return {
        "sensor_type": reading["sensor_type"],
        "measured_at": reading["measured_at"].astimezone(datetime.timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),
        "value": str(reading["value"]),
        "quality": reading["quality"],
    }


def send_readings(base_url, serial, key, readings):
    """Send in batches of up to 500. Return totals across all batches."""
    totals = {"received": 0, "accepted": 0, "rejected": []}
    for start in range(0, len(readings), MAX_BATCH):
        batch = [to_payload(r) for r in readings[start:start + MAX_BATCH]]
        result = _request("POST", api_url(base_url, "/monitoring/api/readings/"), serial, key, {"readings": batch})
        totals["received"] += result["received"]
        totals["accepted"] += result["accepted"]
        totals["rejected"].extend(result["rejected"])
    return totals
