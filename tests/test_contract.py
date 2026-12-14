"""R1–R3: контракт ответа и служебные коды."""
import requests


def test_health(base_url):
    r = requests.get(f"{base_url}/health", timeout=5)
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_response_schema(check):
    r = check("I am agree with you")
    assert r.status_code == 200
    assert r.headers["Content-Type"].startswith("application/json")
    body = r.json()
    assert set(body) >= {"verdict", "errors", "feedback_lang", "suggestion", "level"}
    assert body["verdict"] in {"correct", "error", "wrong_language", "off_topic"}
    for e in body["errors"]:
        assert set(e) >= {"type", "fragment", "fix", "why"}
        assert e["type"] in {"grammar", "vocabulary", "spelling"}


def test_level_is_echoed(check):
    assert check("I live in Minsk", level="B1").json()["level"] == "B1"


def test_wrong_content_type_415(base_url):
    r = requests.post(f"{base_url}/api/v1/check", data="text=hi", timeout=5,
                      headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415


def test_invalid_json_400(base_url):
    r = requests.post(f"{base_url}/api/v1/check", data="{bad json", timeout=5,
                      headers={"Content-Type": "application/json"})
    assert r.status_code == 400 and r.json()["error"] == "invalid_json"


def test_missing_field_400(base_url):
    r = requests.post(f"{base_url}/api/v1/check", json={"lesson_lang": "en", "text": "hi"}, timeout=5)
    assert r.status_code == 400 and r.json()["fields"] == ["level"]


def test_unknown_endpoint_404(base_url):
    assert requests.post(f"{base_url}/api/v1/nope", json={}, timeout=5).status_code == 404
