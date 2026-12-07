"""API üretim betiği: yerel sahte sunucuyla, gerçek ağa çıkmadan."""

import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("generate_api", ROOT / "scripts" / "generate_api.py")
generate_api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate_api)


class FakeAPI(BaseHTTPRequestHandler):
    requests: list = []
    fail_first = 0

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if type(self).fail_first > 0:
            type(self).fail_first -= 1
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"busy")
            return
        prompt = body["messages"][0]["content"]
        payload = {
            "model": "sahte-model",
            "choices": [{"message": {"content": f" cevap: {prompt} "}, "finish_reason": "length" if "uzun" in prompt else "stop"}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 5},
        }
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def api(tmp_path, monkeypatch):
    FakeAPI.requests = []
    FakeAPI.fail_first = 0
    server = HTTPServer(("127.0.0.1", 0), FakeAPI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    data = tmp_path / "data.jsonl"
    rows = [
        {"key": "1", "prompt": "kısa", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]},
        {"key": "2", "prompt": "uzun", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]},
    ]
    data.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    monkeypatch.setenv("SAHTE_KEY", "gizli-anahtar")
    monkeypatch.setattr(generate_api.time, "sleep", lambda s: None)
    run = tmp_path / "run"
    args = [
        "--model", "m", "--run", str(run), "--data", str(data),
        "--base-url", f"http://127.0.0.1:{server.server_port}/v1", "--key-env", "SAHTE_KEY",
    ]
    yield args, run
    server.shutdown()


def test_generates_resumes_and_writes_meta(api, capsys):
    args, run = api
    assert generate_api.main(args + ["--limit", "1"]) == 0
    assert generate_api.main(args) == 0  # kalan tek isteği üretir
    assert len(FakeAPI.requests) == 2
    records = [json.loads(l) for l in (run / "ifeval_tr.responses.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["key"] for r in records] == ["1", "2"]
    assert records[0]["response"] == "cevap: kısa"
    meta = json.loads((run / "meta.json").read_text(encoding="utf-8"))
    assert meta["condition"] == "A0" and meta["source"] == "api"
    assert meta["n_responses"] == 2 and meta["n_truncated"] == 1
    assert meta["returned_models"] == ["sahte-model"]
    assert meta["completion_tokens"] == 10


def test_request_carries_settings_and_key_is_never_stored(api, capsys):
    args, run = api
    assert generate_api.main(args) == 0
    req = FakeAPI.requests[0]
    assert req["path"] == "/v1/chat/completions"
    assert req["auth"] == "Bearer gizli-anahtar"
    assert req["body"]["temperature"] == 0
    assert req["body"]["repetition_penalty"] == 1.1
    assert req["body"]["reasoning"] == {"enabled": False}
    written = "".join(p.read_text(encoding="utf-8") for p in run.iterdir())
    captured = capsys.readouterr()
    assert "gizli-anahtar" not in written + captured.out + captured.err


def test_retries_on_server_errors(api):
    args, _run = api
    FakeAPI.fail_first = 2
    assert generate_api.main(args + ["--limit", "1"]) == 0
    assert len(FakeAPI.requests) == 3


def test_missing_key_stops_before_any_request(api, monkeypatch):
    args, _run = api
    monkeypatch.delenv("SAHTE_KEY")
    assert generate_api.main(args) == 2
    assert FakeAPI.requests == []
