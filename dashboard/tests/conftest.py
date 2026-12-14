import os, sys, tempfile
from pathlib import Path

DASH = Path(__file__).resolve().parent.parent

# Fake Pi root with stub scripts, created BEFORE the app module is imported
# (the app reads PISERVER_HOME at import time).
TMP = tempfile.mkdtemp(prefix="piserver-test-")
SCRIPTS = os.path.join(TMP, "scripts")
os.makedirs(SCRIPTS)
os.makedirs(os.path.join(TMP, "stacks"))

STUBS = {
    "00_preflight.py": 'print("preflight-ok")\n',
    "01_system_prep.py": 'import time; time.sleep(2); print("prep-ok")\n',
    "02_install_docker.py": 'print("docker-ok")\n',
    "03_storage.py": 'input(); print("formatted-ok")\n',
    "04_swarm.py": 'print("swarm-ok")\n',
    "05_pihole.py": 'print("pihole-ok")\n',
    "06_plex.py": 'print("plex-ok")\n',
    "07_homeassistant.py": 'print("ha-ok")\n',
    "08_samba.py": 'print("samba-failing"); raise SystemExit(3)\n',
    "09_stacks.py": 'import sys; print("stacks-" + (sys.argv[1] if len(sys.argv) > 1 else "status"))\n',
    "10_maintenance.py": 'import sys; print("maint-" + (sys.argv[1] if len(sys.argv) > 1 else "?"))\n',
}
for name, body in STUBS.items():
    with open(os.path.join(SCRIPTS, name), "w") as f:
        f.write(body)

os.environ["PISERVER_HOME"] = TMP
os.environ["PISERVER_STATE_FILE"] = os.path.join(TMP, "state.json")
os.environ["TANK"] = os.path.join(TMP, "tank")

sys.path.insert(0, str(DASH))
