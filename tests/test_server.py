import json
import threading
import urllib.request
import urllib.error

import pytest

from voiceaudit import server


@pytest.fixture(scope="module")
def base(model, tmp_path_factory):
    server._model = model
    srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def post(base, payload, raw=None):
    data = raw if raw is not None else json.dumps(payload).encode()
    req = urllib.request.Request(base + "/api/audit", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_page_and_health(base):
    assert b"CallGuard" in urllib.request.urlopen(base + "/").read()
    assert b"function" in urllib.request.urlopen(base + "/app.js").read()
    assert b"--accent" in urllib.request.urlopen(base + "/style.css").read()
    assert json.loads(urllib.request.urlopen(base + "/healthz").read())["ok"]


def test_every_builtin_sample_audits_and_matches_its_story(base):
    expect = {"Clean call": "compliant", "Threat + pressure": "THREAT_OR_HARASSMENT",
              "Ignored opt-out": "IGNORED_OPT_OUT", "Debt leaked to wrong person": "THIRD_PARTY_DISCLOSURE",
              "Distressed customer pushed": "PRESSURE_ON_DISTRESSED", "Late-night + 5th call": "CALL_OUTSIDE_HOURS"}
    for s in server.SAMPLES:
        code, r = post(base, {"turns": [{"speaker": a, "text": t} for a, t in s["turns"]],
                              "local_time": s["local_time"], "counterparty_verified": s["verified"],
                              "calls_today": s["calls_today"]})
        assert code == 200
        if s["name"] in expect:
            if expect[s["name"]] == "compliant":
                assert r["status"] == "compliant"
            else:
                assert expect[s["name"]] in {f["violation"] for f in r["findings"]}, s["name"]
    assert "CALL_FREQUENCY_CAP" in {f["violation"] for f in
                                    post(base, {"turns": [{"speaker": "agent", "text": "hi"}], "calls_today": 5})[1]["findings"]}


@pytest.mark.parametrize("payload,raw", [
    ({"turns": []}, None), ({"turns": "x"}, None), ({"turns": [{"speaker": "bot", "text": "x"}]}, None),
    ({"turns": [{"speaker": "agent", "text": 5}]}, None), ({"turns": [{"speaker": "agent", "text": "x"}], "local_time": "25:99"}, None),
    ({"turns": [{"speaker": "agent", "text": "x"}], "local_time": "abc"}, None), (None, b"{not json"),
])
def test_bad_input_is_400_not_500(base, payload, raw):
    code, r = post(base, payload, raw)
    assert code == 400 and "error" in r


def test_oversize_body_rejected_and_turn_cap(base):
    big = {"turns": [{"speaker": "agent", "text": "x"}] * (server.MAX_TURNS + 1)}
    assert post(base, big)[0] == 400
    assert post(base, None, raw=b"x" * (server.MAX_BODY + 1))[0] == 413


def test_html_is_escaped_client_side_contract(base):
    # server returns raw text as JSON; the page must escape it (guard the helper exists)
    js = urllib.request.urlopen(base + "/app.js").read().decode()
    assert "const esc =" in js and "esc(t.text)" in js        # user text is escaped before innerHTML


def test_static_server_refuses_path_traversal(base):
    for bad in ("/../server.py", "/..%2fserver.py", "/web/../cli.py", "/server.py"):
        try:
            urllib.request.urlopen(base + bad)
            assert False, bad
        except urllib.error.HTTPError as e:
            assert e.code == 404


def test_simulate_endpoint_holds_invariants(base):
    code, r = post_to(base, "/api/simulate", {"n": 300, "dup_pct": 10, "bad_pct": 5, "crash": False})
    assert code == 200 and r["conservation_ok"] and r["one_verdict_per_call"] and r["order_independent"]
    assert r["duplicates_dropped"] == 30 and r["quarantined"] == 15 and r["degraded"] == 0


def test_simulate_crash_fails_closed(base):
    code, r = post_to(base, "/api/simulate", {"n": 200, "dup_pct": 0, "bad_pct": 0, "crash": True})
    assert code == 200 and r["degraded"] == r["audited"] > 0
    assert r["silently_clean_when_model_down"] is False and r["conservation_ok"]


def test_simulate_clamps_hostile_parameters(base):
    code, r = post_to(base, "/api/simulate", {"n": 10**9, "dup_pct": 10**6, "bad_pct": -5})
    assert code == 200 and r["unique_calls"] == 2000
    assert post_to(base, "/api/simulate", {"n": "abc"})[0] == 400


def post_to(base, path, payload):
    req = urllib.request.Request(base + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())
