import json, pathlib, sys, threading
import pytest, requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import tutor_server  # noqa: E402


@pytest.fixture(scope="session")
def base_url():
    srv = tutor_server.make_server(0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture
def check(base_url):
    def _check(text, lang="en", level="A2", **kw):
        payload = {"lesson_lang": lang, "level": level, "text": text}
        payload.update(kw)
        return requests.post(f"{base_url}/api/v1/check", json=payload, timeout=5)
    return _check


def load_golden():
    return json.loads((ROOT / "golden_set.json").read_text(encoding="utf-8"))
