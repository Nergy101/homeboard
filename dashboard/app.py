#!/usr/bin/env python3
"""Pi Server Dashboard - web UI + API that runs and monitors the setup steps.

Run on the Pi as root (see piserver-dashboard.service):
    uvicorn app:app --host 0.0.0.0 --port 8000
Then open http://<pi-ip>:8000/
"""
import json, os, shutil, subprocess, sys, threading, time
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

try:
    import docker
except ImportError:  # the dashboard still works; /api/containers falls back to the CLI
    docker = None

BASE = os.path.dirname(os.path.abspath(__file__))
PISERVER_HOME = os.environ.get("PISERVER_HOME", "/opt/piserver")
SCRIPTS_DIR = os.path.join(PISERVER_HOME, "scripts")
STACKS_DIR = os.path.join(PISERVER_HOME, "stacks")
ENV_FILE = os.path.join(PISERVER_HOME, ".env")
STATE_FILE = os.environ.get("PISERVER_STATE_FILE", os.path.join(PISERVER_HOME, "state.json"))
TANK = os.environ.get("TANK", "/mnt/tank")

COMPOSE_NAMES = ("compose.yaml", "compose.yml", "docker-compose.yaml",
                 "docker-compose.yml")

app = FastAPI(title="Pi Server Dashboard")

# --------------------------------------------------------------------------
# Step registry + system probes (how we know a step is already done)
# --------------------------------------------------------------------------

def _sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30)

def probe_01():
    try:
        return open("/etc/hostname").read().strip() == "piserver"
    except OSError:
        return False

def probe_02():
    return (shutil.which("docker") is not None
            and _sh(["docker", "compose", "version"]).returncode == 0)

def probe_03():
    return os.path.ismount(TANK)

def probe_04():
    try:
        return _sh(["docker", "info", "--format",
                    "{{.Swarm.LocalNodeState}}"]).stdout.strip() == "active"
    except Exception:
        return False

def probe_service(svc, container):
    def probe():
        if not os.path.exists(f"/opt/{svc}/compose.yaml"):
            return False
        try:
            return _sh(["docker", "inspect", "--format",
                        "{{.State.Running}}", container]).stdout.strip() == "true"
        except Exception:
            return False
    return probe

def probe_08():
    try:
        conf = open("/etc/samba/smb.conf").read()
    except OSError:
        return False
    return ("[tank]" in conf
            and _sh(["systemctl", "is-active", "smbd"]).stdout.strip() == "active")

PROBES = {
    "01": probe_01,
    "02": probe_02,
    "03": probe_03,
    "04": probe_04,
    "05": probe_service("pihole", "pihole"),
    "06": probe_service("plex", "plex"),
    "07": probe_service("homeassistant", "homeassistant"),
    "08": probe_08,
}

STEPS = [
    dict(id="00", title="Pre-flight checks", script="00_preflight.py",
         desc="Verify architecture, RAM, disk space and Pi model.", confirm=False),
    dict(id="01", title="System prep", script="01_system_prep.py",
         desc="Update packages, install base tools, free port 53, set hostname.",
         confirm=False),
    dict(id="02", title="Install Docker", script="02_install_docker.py",
         desc="Docker Engine + compose plugin, log rotation, docker group.",
         confirm=False),
    dict(id="03", title="Storage: format & mount /mnt/tank",
         script="03_storage.py",
         desc="WARNING: formats the external drive, then creates the folder "
              "structure. All data on the drive is lost.", confirm=True),
    dict(id="04", title="Docker Swarm", script="04_swarm.py",
         desc="Init single-node swarm, label node, save worker join command.",
         confirm=False),
    dict(id="05", title="Pi-hole", script="05_pihole.py",
         desc="DNS ad-blocker on :53, admin UI on :8080.", confirm=False),
    dict(id="06", title="Plex", script="06_plex.py",
         desc="Media server on :32400 (needs a fresh PLEX_CLAIM in .env).",
         confirm=False),
    dict(id="07", title="Home Assistant", script="07_homeassistant.py",
         desc="Home automation on :8123.", confirm=False),
    dict(id="08", title="Samba NAS", script="08_samba.py",
         desc=r"Password-protected share \\<pi-ip>\tank from /mnt/tank/shares.",
         confirm=False),
    dict(id="09", title="Start all stacks", script="09_stacks.py", action="up",
         desc="Runs `09_stacks.py up` for every stack in the stacks dir.",
         confirm=False),
    dict(id="10", title="Maintenance", script="10_maintenance.py",
         action="update", actions=["update", "backup", "prune"],
         desc="Run via the action buttons: update | backup | prune.",
         confirm=False),
]
STEPS_BY_ID = {s["id"]: s for s in STEPS}

# --------------------------------------------------------------------------
# State + background runner
# --------------------------------------------------------------------------

RUNNING = {}            # sid -> {"proc", "log", "started"}
ALL_RUNNING = {"flag": False}
RUN_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
LOG_TAIL = 400          # lines kept per running step

def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {"steps": {}}

def save_state(st):
    with STATE_LOCK:
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(st, f, indent=2)
        os.replace(tmp, STATE_FILE)

def last_run(sid):
    return load_state().get("steps", {}).get(sid)

def step_status(sid):
    with RUN_LOCK:
        if sid in RUNNING:
            return "running"
    probe = PROBES.get(sid)
    if probe:
        try:
            if probe():
                return "done"
        except Exception:
            pass
    lr = last_run(sid)
    if lr:
        if lr.get("status") == "failed":
            return "failed"
        if lr.get("status") == "success":
            return "done"
    return "not-run"

def _execute(sid, action=None, confirm=False):
    """Run a step's script (blocking); updates RUNNING and the state file."""
    s = STEPS_BY_ID[sid]
    script = os.path.join(SCRIPTS_DIR, s["script"])
    if not os.path.exists(script):
        raise HTTPException(500, f"script not found: {script}")
    args = [sys.executable, script] + ([action] if action else [])
    stdin = subprocess.PIPE if s.get("confirm") else subprocess.DEVNULL
    proc = subprocess.Popen(args, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, stdin=stdin,
                            text=True, bufsize=1)
    entry = {"proc": proc, "log": [], "started": time.time()}
    with RUN_LOCK:
        RUNNING[sid] = entry
    rc = -1
    try:
        if s.get("confirm") and confirm:
            try:  # answer the script's interactive "Press Enter to format"
                proc.stdin.write("\n")
                proc.stdin.close()
            except (BrokenPipeError, OSError):
                pass
        for line in proc.stdout:
            entry["log"].append(line)
            if len(entry["log"]) > LOG_TAIL:
                del entry["log"][:len(entry["log"]) - LOG_TAIL]
        rc = proc.wait()
    finally:
        with RUN_LOCK:
            RUNNING.pop(sid, None)
    entry["log"].append(f"\n[exit code {rc}]\n")
    st = load_state()
    st.setdefault("steps", {})[sid] = {
        "status": "success" if rc == 0 else "failed",
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "log": "".join(entry["log"][-200:]),
    }
    save_state(st)
    return rc

def _any_running():
    with RUN_LOCK:
        if any(r["proc"].poll() is None for r in RUNNING.values()):
            return True
    return ALL_RUNNING["flag"]

# --------------------------------------------------------------------------
# Stack helpers (plain docker compose, reused by the API)
# --------------------------------------------------------------------------

def stack_names():
    if not os.path.isdir(STACKS_DIR):
        return []
    return sorted(d for d in os.listdir(STACKS_DIR)
                  if any(os.path.exists(f"{STACKS_DIR}/{d}/{n}")
                         for n in COMPOSE_NAMES))

def run_stack(name, *args):
    d = f"{STACKS_DIR}/{name}"
    cf = next(n for n in COMPOSE_NAMES if os.path.exists(f"{d}/{n}"))
    cmd = ["docker", "compose", "--env-file", ENV_FILE,
           "-p", name, "-f", f"{d}/{cf}", *args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return {"stack": name, "ok": r.returncode == 0, "output": r.stdout + r.stderr}

# --------------------------------------------------------------------------
# API: setup steps
# --------------------------------------------------------------------------

@app.get("/api/steps")
def api_steps():
    out = []
    for s in STEPS:
        lr = last_run(s["id"]) or {}
        out.append({
            "id": s["id"], "title": s["title"], "desc": s["desc"],
            "status": step_status(s["id"]),
            "confirm": s.get("confirm", False),
            "actions": s.get("actions", []),
            "last_run": {"status": lr.get("status"),
                         "finished_at": lr.get("finished_at")},
        })
    return out

@app.get("/api/steps/{sid}")
def api_step_detail(sid: str):
    if sid not in STEPS_BY_ID:
        raise HTTPException(404, "unknown step")
    with RUN_LOCK:
        entry = RUNNING.get(sid)
        running = entry is not None
        log = "".join(entry["log"]) if entry else None
    if log is None:
        log = (last_run(sid) or {}).get("log", "")
    return {"id": sid, "status": step_status(sid), "running": running, "log": log}

@app.post("/api/steps/{sid}/run")
def api_run_step(sid: str, action: str = None, confirm: bool = False):
    s = STEPS_BY_ID.get(sid)
    if not s:
        raise HTTPException(404, "unknown step")
    if s.get("confirm") and not confirm:
        raise HTTPException(400, "this step is destructive; pass confirm=true")
    if "actions" in s:
        action = action or s["action"]
        if action not in s["actions"]:
            raise HTTPException(400, f"action must be one of {s['actions']}")
    else:
        action = action or s.get("action")
    if _any_running():
        raise HTTPException(409, "another step is already running")
    threading.Thread(target=_execute, args=(sid, action, confirm),
                     daemon=True).start()
    return {"started": True, "step": sid, "action": action}

@app.post("/api/steps/run-all")
def api_run_all(confirm: bool = False):
    """Run every pending step in order. Destructive steps need confirm=true."""
    if _any_running():
        raise HTTPException(409, "another step is already running")
    ALL_RUNNING["flag"] = True

    def job():
        try:
            for s in STEPS:
                if step_status(s["id"]) == "done":
                    continue
                if s.get("confirm") and not confirm:
                    st = load_state()
                    st.setdefault("steps", {})[s["id"]] = {
                        "status": "skipped",
                        "finished_at": datetime.now(timezone.utc).isoformat(),
                        "log": "skipped: destructive step, run it manually with confirm",
                    }
                    save_state(st)
                    continue
                _execute(s["id"], action=s.get("action"), confirm=confirm)
        finally:
            ALL_RUNNING["flag"] = False

    threading.Thread(target=job, daemon=True).start()
    return {"started": True, "confirm": confirm}

# --------------------------------------------------------------------------
# API: system, containers, stacks
# --------------------------------------------------------------------------

@app.get("/api/system")
def api_system():
    disk = shutil.disk_usage(TANK if os.path.exists(TANK) else "/")
    try:
        temp = int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000
    except (OSError, ValueError):
        temp = None
    try:
        swarm = _sh(["docker", "info", "--format",
                     "{{.Swarm.LocalNodeState}}"]).stdout.strip() or "unknown"
    except Exception:
        swarm = "unknown"
    try:
        hostname = open("/etc/hostname").read().strip()
    except OSError:
        hostname = None
    return {"cpu_temp_c": temp, "hostname": hostname, "swarm": swarm,
            "tank_total_gb": round(disk.total / 1024**3, 1),
            "tank_free_gb": round(disk.free / 1024**3, 1)}

@app.get("/api/containers")
def api_containers():
    if docker is not None:
        try:
            client = docker.from_env()
            return [{"name": c.name,
                     "image": c.image.tags[0] if c.image.tags else "?",
                     "state": c.status,
                     "status": c.attrs["State"]["Status"]}
                    for c in client.containers.list(all=True)]
        except Exception:
            pass
    r = subprocess.run(["docker", "ps", "-a", "--format", "{{json .}}"],
                         capture_output=True, text=True)
    out = []
    for line in r.stdout.strip().splitlines():
        try:
            d = json.loads(line)
            out.append({"name": d.get("Names", "?"), "image": d.get("Image", "?"),
                        "state": d.get("State", "?"), "status": d.get("Status", "?")})
        except json.JSONDecodeError:
            pass
    return out

@app.get("/api/stacks")
def api_stacks():
    return [{"name": s,
             "running": run_stack(s, "ps", "-q")["output"].strip() != ""}
            for s in stack_names()]

@app.post("/api/stacks/{name}/{action}")
def api_stack_action(name: str, action: str):
    if name not in stack_names():
        raise HTTPException(404, "unknown stack")
    if action not in ("up", "down", "restart", "pull"):
        raise HTTPException(400, "action must be up|down|restart|pull")
    if action == "restart":
        run_stack(name, "restart")
        return {"stack": name, "ok": True, "output": "restarted"}
    return run_stack(name, action, "-d" if action == "up" else None)

# --------------------------------------------------------------------------
# Web UI
# --------------------------------------------------------------------------

@app.get("/")
def home():
    return FileResponse(os.path.join(BASE, "static", "index.html"))

app.mount("/static", StaticFiles(directory=os.path.join(BASE, "static")),
          name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
