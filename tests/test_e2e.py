import json
import subprocess
import sys
import os

ROOT = os.path.join(os.path.dirname(__file__), "..")


def run(args, **kw):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    return subprocess.run([sys.executable, "-m", "voiceaudit", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, **kw)


def test_small_end_to_end_run_produces_all_artifacts(tmp_path):
    out = tmp_path / "o"
    r = run(["run", "--out", str(out), "--n-train", "800", "--n-eval", "600", "--n-throughput", "2000"])
    assert r.returncode == 0, r.stderr[-2000:]
    m = json.loads((out / "metrics.json").read_text())
    assert m["throughput"]["conservation_ok"] and m["determinism"]["identical"]
    assert (out / "report.html").stat().st_size > 2000 and (out / "model.joblib").exists()


def test_generate_then_audit_roundtrip_handles_garbage_lines(tmp_path):
    out = tmp_path / "o"
    assert run(["run", "--out", str(out), "--n-train", "800", "--n-eval", "300", "--n-throughput", "500"]).returncode == 0
    calls = tmp_path / "c.jsonl"
    assert run(["generate", "--n", "50", "--output", str(calls)]).returncode == 0
    with open(calls, "a") as f:
        f.write("{not json}\n")
    res = tmp_path / "v.jsonl"
    r = run(["audit", "--input", str(calls), "--model", str(out / "model.joblib"), "--output", str(res)])
    assert r.returncode == 0, r.stderr[-1500:]
    assert "quarantined=1" in r.stdout
    rows = [json.loads(l) for l in open(res)]
    assert len(rows) == 50 and all("findings" in x for x in rows)
