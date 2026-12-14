#!/usr/bin/env python3
"""Pi Server Dashboard - web UI + API that runs and monitors the setup steps.

Run on the Pi as root (see piserver-dashboard.service):
    uvicorn app:app --host 0.0.0.0 --port 8000
Then open http://<pi-ip>:8000/
"""
import json, math, os, shutil, subprocess, sys, threading, time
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

# Demo mode (local checking on a laptop): PISERVER_DEMO=1 serves simulated
# system/container/pi-hole data instead of probing the real host.
DEMO = os.environ.get("PISERVER_DEMO") == "1"
DEMO_STARTED = time.time()
DEMO_BASE_UPTIME_S = 12 * 86400 + 4 * 3600   # pretend the Pi booted 12d 4h ago

DEMO_CONTAINERS = [
    # name, image, state, status, compose project
    ("plex", "lscr.io/linuxserver/plex:latest", "running", "Up 12 days", None),
    ("pihole", "pihole/pihole:latest", "running", "Up 12 days", None),
    ("homeassistant", "ghcr.io/home-assistant/home-assistant:stable", "running", "Up 12 days", None),
    ("beszel", "henrygd/beszel:latest", "running", "Up 12 days", "beszel"),
    ("beszel-agent", "henrygd/beszel-agent:latest", "running", "Up 12 days", "beszel"),
    ("blog", "nergy101/blog:latest", "running", "Up 3 days", "blog"),
    ("dockhand", "ghcr.io/dockhand/dockhand:latest", "exited", "Exited (0) 2 hours ago", "dockhand"),
    ("homepage", "ghcr.io/gethomepage/homepage:latest", "running", "Up 12 days", "homepage"),
    ("kuma", "louislam/uptime-kuma:1", "running", "Up 12 days", "kuma"),
    ("nginx-proxy-manager", "jc21/nginx-proxy-manager:latest", "running", "Up 12 days", "nginx-proxy-manager"),
    ("umami", "ghcr.io/umami-software/umami:postgresql-latest", "running", "Up 5 days", "umami"),
    ("umami-db", "postgres:15-alpine", "running", "Up 5 days", "umami"),
    ("watchtower", "containrrr/watchtower:latest", "running", "Up 12 days", "watchtower"),
]
DEMO_STACK_STOPPED = {"dockhand"}   # stacks shown as stopped in demo mode

def _demo_uptime():
    secs = int(DEMO_BASE_UPTIME_S + time.time() - DEMO_STARTED)
    d, rest = divmod(secs, 86400)
    h, m = divmod(rest, 3600)
    return f"{d}d {h}h {m // 60}m"

def _demo_system():
    t = time.time()
    return {
        "cpu_temp_c": round(47.5 + 2.1 * math.sin(t / 90.0) + 0.4 * math.sin(t / 13.0), 1),
        "hostname": "piserver",
        "ip": _lan_ip() or "192.168.1.10",
        "swarm": "active",
        "uptime": _demo_uptime(),
        "ram_used_gb": round(5.2 + 0.5 * math.sin(t / 240.0), 1),
        "ram_total_gb": 16,
        "tank_total_gb": 931.5,
        "tank_free_gb": round(612.4 + 3 * math.sin(t / 600.0), 1),
    }

def _demo_pihole24h():
    pts = []
    for h in range(24):
        base = 2600 + round(1800 * math.sin(h / 3.2))
        pts.append({"h": f"{h:02d}:00", "queries": base,
                    "blocked": round(base * (0.14 + 0.05 * math.sin(h / 1.7 + 1)))})
    tq = sum(p["queries"] for p in pts)
    tb = sum(p["blocked"] for p in pts)
    return {"points": pts, "total_queries": tq, "total_blocked": tb,
            "block_pct": round(tb / tq * 100, 1)}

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
    lr = last_run(sid)
    if DEMO:
        # pretend the Pi is already set up; step 10 starts as not-run
        if lr and lr.get("status") == "failed":
            return "failed"
        if sid == "10" and not lr:
            return "not-run"
        return "done"
    probe = PROBES.get(sid)
    if probe:
        try:
            if probe():
                return "done"
        except Exception:
            pass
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

def _ram_gb():
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.strip().split()[0]) * 1024
        total = info["MemTotal"]
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        return round((total - avail) / 1024**3, 1), round(total / 1024**3, 1)
    except (OSError, ValueError):
        return None, None

def _uptime_str():
    try:
        secs = float(open("/proc/uptime").read().split()[0])
    except (OSError, ValueError):
        return None
    d, secs = divmod(int(secs), 86400)
    h, m = divmod(secs, 3600)
    return f"{d}d {h}h {m // 60}m" if d else f"{h}h {m // 60}m"

def _lan_ip():
    r = _sh(["hostname", "-I"])
    return r.stdout.split()[0] if r.returncode == 0 and r.stdout.split() else None

@app.get("/api/system")
def api_system():
    if DEMO:
        return _demo_system()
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
    ram_used, ram_total = _ram_gb()
    return {"cpu_temp_c": temp, "hostname": hostname, "ip": _lan_ip(),
            "swarm": swarm, "uptime": _uptime_str(),
            "ram_used_gb": ram_used, "ram_total_gb": ram_total,
            "tank_total_gb": round(disk.total / 1024**3, 1),
            "tank_free_gb": round(disk.free / 1024**3, 1)}

def _container_row(name, image, state, status, project=None):
    return {"name": name, "image": image, "state": state, "status": status,
            "project": project}

@app.get("/api/containers")
def api_containers():
    if DEMO:
        return [_container_row(*row) for row in DEMO_CONTAINERS]
    if docker is not None:
        try:
            client = docker.from_env()
            return [_container_row(
                        c.name,
                        c.image.tags[0] if c.image.tags else "?",
                        c.status, c.attrs["State"]["Status"],
                        c.labels.get("com.docker.compose.project"))
                    for c in client.containers.list(all=True)]
        except Exception:
            pass
    r = subprocess.run(["docker", "ps", "-a", "--format", "{{json .}}"],
                         capture_output=True, text=True)
    out = []
    for line in r.stdout.strip().splitlines():
        try:
            d = json.loads(line)
            project = None
            labels = d.get("Labels", "") or ""
            for part in labels.split(","):
                if part.startswith("com.docker.compose.project="):
                    project = part.split("=", 1)[1]
            out.append(_container_row(d.get("Names", "?"), d.get("Image", "?"),
                                      d.get("State", "?"), d.get("Status", "?"),
                                      project))
        except json.JSONDecodeError:
            pass
    return out

# --------------------------------------------------------------------------
# API: core services (plex / pihole / homeassistant / samba)
# --------------------------------------------------------------------------

SERVICE_TARGETS = {"plex": "plex", "pihole": "pihole",
                   "homeassistant": "homeassistant", "samba": "samba"}

@app.get("/api/services")
def api_services():
    """Core services with their live state, for the Overview tab."""
    containers = {c["name"]: c for c in api_containers()}
    steps = {s["id"]: s for s in api_steps()}
    out = []
    for name, container in (("plex", "plex"), ("pihole", "pihole"),
                            ("homeassistant", "homeassistant")):
        c = containers.get(container)
        out.append({"id": name, "name": name, "container": container,
                    "state": (c["state"] if c else "missing")})
    samba_done = steps.get("08", {}).get("status") == "done"
    out.append({"id": "samba", "name": "samba", "container": None,
                "state": "running" if samba_done else "stopped"})
    return out

@app.post("/api/services/{name}/restart")
def api_service_restart(name: str):
    if name not in SERVICE_TARGETS:
        raise HTTPException(404, "unknown service")
    if name == "samba":
        r = _sh(["systemctl", "restart", "smbd"])
    else:
        r = _sh(["docker", "restart", SERVICE_TARGETS[name]])
    return {"service": name, "ok": r.returncode == 0,
            "output": (r.stdout + r.stderr).strip()}

@app.get("/api/stacks")
def api_stacks():
    if DEMO:
        return [{"name": s, "running": s not in DEMO_STACK_STOPPED}
                for s in stack_names()]
    return [{"name": s,
             "running": run_stack(s, "ps", "-q")["output"].strip() != ""}
            for s in stack_names()]

@app.get("/api/pihole24h")
def api_pihole24h():
    """Pi-hole query history for the overview chart. Demo mode only for now;
    on the Pi this proxies the Pi-hole API (TODO), so the UI falls back to
    'no data' when this returns 404."""
    if DEMO:
        return _demo_pihole24h()
    raise HTTPException(404, "pi-hole history not available")

@app.get("/api/pihole/summary")
def api_pihole_summary():
    """Pi-hole summary stats + top lists. Demo mode only; 404 on the real Pi
    until the Pi-hole API proxy is implemented."""
    if DEMO:
        ph = _demo_pihole24h()
        t = time.time()
        wobble = lambda base, amp: round(base + amp * math.sin(t / 300.0))
        return {
            "status": "enabled",
            "dns_queries_today": ph["total_queries"],
            "ads_blocked_today": ph["total_blocked"],
            "ads_percentage_today": ph["block_pct"],
            "domains_being_blocked": 148213,
            "clients_ever": 9,
            "clients_active": 7,
            "top_blocked": [
                {"domain": "doubleclick.net", "count": wobble(1843, 60)},
                {"domain": "googleads.g.doubleclick.net", "count": wobble(1204, 45)},
                {"domain": "analytics.google.com", "count": wobble(987, 30)},
                {"domain": "adservice.google.com", "count": wobble(743, 25)},
                {"domain": "graph.facebook.com", "count": wobble(512, 20)},
                {"domain": "telemetry.nergy.space", "count": wobble(388, 15)},
            ],
            "top_clients": [
                {"client": "192.168.1.50", "count": wobble(21340, 400)},
                {"client": "192.168.1.61", "count": wobble(15980, 300)},
                {"client": "192.168.1.72", "count": wobble(11204, 250)},
                {"client": "192.168.1.10", "count": wobble(6120, 120)},
            ],
        }
    raise HTTPException(404, "pi-hole summary not available")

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
