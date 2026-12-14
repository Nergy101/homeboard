import os, time

import pytest
from fastapi.testclient import TestClient

import app as dash

client = TestClient(dash.app)


def wait_status(sid, want, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        d = client.get(f"/api/steps/{sid}").json()
        if d["status"] in want:
            return d
        time.sleep(0.2)
    raise AssertionError(f"step {sid} did not reach {want}: {d['status']}")


def test_steps_list_shape():
    r = client.get("/api/steps")
    assert r.status_code == 200
    steps = r.json()
    assert [s["id"] for s in steps] == [f"{i:02d}" for i in range(11)]
    for s in steps:
        assert s["status"] in ("not-run", "done", "failed", "running", "skipped")
    step03 = next(s for s in steps if s["id"] == "03")
    assert step03["confirm"] is True
    step10 = next(s for s in steps if s["id"] == "10")
    assert step10["actions"] == ["update", "backup", "prune"]


def test_run_step_success():
    r = client.post("/api/steps/00/run")
    assert r.status_code == 200 and r.json()["started"] is True
    d = wait_status("00", {"done"})
    assert "preflight-ok" in d["log"]
    assert "[exit code 0]" in d["log"]


def test_run_step_failure_marks_failed():
    client.post("/api/steps/08/run")
    d = wait_status("08", {"failed"})
    assert "samba-failing" in d["log"]
    assert "[exit code 3]" in d["log"]


def test_destructive_step_requires_confirm():
    r = client.post("/api/steps/03/run")
    assert r.status_code == 400
    r = client.post("/api/steps/03/run?confirm=true")
    assert r.status_code == 200
    d = wait_status("03", {"done"})
    assert "formatted-ok" in d["log"]   # the stub's input() got the newline


def test_conflict_while_running():
    client.post("/api/steps/01/run")          # stub sleeps 2s
    time.sleep(0.3)
    r = client.post("/api/steps/02/run")
    assert r.status_code == 409
    wait_status("01", {"done"})


def test_unknown_step_404():
    assert client.get("/api/steps/99").status_code == 404
    assert client.post("/api/steps/99/run").status_code == 404


def test_probe_marks_done(monkeypatch):
    monkeypatch.setitem(dash.PROBES, "02", lambda: True)
    steps = {s["id"]: s for s in client.get("/api/steps").json()}
    assert steps["02"]["status"] == "done"


def test_maintenance_action_validation():
    r = client.post("/api/steps/10/run?action=bogus")
    assert r.status_code == 400
    r = client.post("/api/steps/10/run?action=backup")
    assert r.status_code == 200
    d = wait_status("10", {"done"})
    assert "maint-backup" in d["log"]


def test_run_all_skips_destructive_without_confirm(monkeypatch):
    for sid in ("00", "01", "02"):
        monkeypatch.setitem(dash.PROBES, sid, lambda: True)  # pretend already done
    if os.path.exists(dash.STATE_FILE):    # start from a clean slate
        os.remove(dash.STATE_FILE)
    r = client.post("/api/steps/run-all?confirm=false")
    assert r.status_code == 200
    deadline = time.time() + 20
    while time.time() < deadline:
        steps = {s["id"]: s for s in client.get("/api/steps").json()}
        if steps["03"]["last_run"]["status"] == "skipped" and steps["10"]["status"] == "done":
            break
        time.sleep(0.3)
    else:
        raise AssertionError("run-all did not finish")
    assert steps["03"]["status"] == "not-run"   # never executed
    assert "skipped" in client.get("/api/steps/03").json()["log"]


def test_stacks_endpoints():
    stacks_dir = dash.STACKS_DIR
    os.makedirs(os.path.join(stacks_dir, "demo"))
    with open(os.path.join(stacks_dir, "demo", "compose.yaml"), "w") as f:
        f.write("services: {}")
    names = [s["name"] for s in client.get("/api/stacks").json()]
    assert "demo" in names
    assert client.post("/api/stacks/nope/up").status_code == 404
    assert client.post("/api/stacks/demo/bogus").status_code == 400
    # docker is absent in the test env, so the command fails gracefully
    r = client.post("/api/stacks/demo/up")
    assert r.status_code == 200 and r.json()["ok"] is False


def test_system_endpoint():
    r = client.get("/api/system")
    assert r.status_code == 200
    body = r.json()
    assert "tank_free_gb" in body and "swarm" in body
