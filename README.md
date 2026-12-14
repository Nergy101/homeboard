# Raspberry Pi Server

Step-by-step, script-driven setup for a single Raspberry Pi (4 or 5, 8 GB
recommended, Raspberry Pi OS Lite 64-bit, Bookworm): Plex, Pi-hole, Home
Assistant, a Samba NAS share, Docker Swarm, arbitrary compose stacks, and a
FastAPI dashboard skeleton on top.

## Repo layout

```
├── .env.example            # copy to /opt/piserver/.env on the Pi and fill in
├── scripts/                # numbered, idempotent setup scripts (run with sudo)
│   ├── 00_preflight.py
│   ├── 01_system_prep.py
│   ├── 02_install_docker.py
│   ├── 03_storage.py
│   ├── 04_swarm.py
│   ├── 05_pihole.py
│   ├── 06_plex.py
│   ├── 07_homeassistant.py
│   ├── 08_samba.py
│   ├── 09_stacks.py
│   └── 10_maintenance.py
└── dashboard/              # FastAPI skeleton (app.py + requirements.txt)
```

On the Pi, this repo's `scripts/` and `dashboard/` live under
`/opt/piserver/`, and all service compose files are written by the scripts
into `/opt/<service>/compose.yaml`. Stacks live in
`/opt/piserver/stacks/<name>/`.

## Run order (on the Pi)

```bash
sudo mkdir -p /opt/piserver/scripts /opt/piserver/stacks
cp .env.example /opt/piserver/.env        # then edit values
sudo python3 scripts/00_preflight.py
sudo python3 scripts/01_system_prep.py   # reboot if kernel upgraded
sudo python3 scripts/02_install_docker.py  # re-login afterwards
sudo python3 scripts/03_storage.py
sudo python3 scripts/04_swarm.py
sudo python3 scripts/05_pihole.py        # then point router DNS at the Pi
sudo python3 scripts/06_plex.py          # needs fresh PLEX_CLAIM in .env
sudo python3 scripts/07_homeassistant.py
sudo python3 scripts/08_samba.py
sudo python3 scripts/09_stacks.py import /where/your/composes/live
sudo python3 scripts/09_stacks.py up
```

## Services

| Service | Port | Access |
|---|---|---|
| Plex | 32400 | `http://<pi-ip>:32400/web` |
| Pi-hole | 8080 | `http://<pi-ip>:8080/admin` |
| Home Assistant | 8123 | `http://<pi-ip>:8123` |
| NAS (Samba) | 445 | `\\<pi-ip>\tank` |
| Dashboard API | 8000 | `http://<pi-ip>:8000/docs` |

## Dashboard (web UI + API)

A product-style dashboard that runs the setup for you and shows live status:

- **Setup steps panel** — all 11 scripts (00–10) with a status badge
  (`not-run` / `running` / `done` / `failed`), detected by probing the system
  (hostname, docker, `/mnt/tank` mount, swarm state, running containers,
  samba config). One-click **Run**, per-step **log drawer** with live output,
  and **▶ Run all pending** to execute everything in order. The destructive
  storage step (03) requires an explicit confirmation.
- **Stacks panel** — every stack in `/opt/piserver/stacks/` with
  up / down / restart / pull buttons.
- **Containers + system card** — CPU temp, tank disk usage, swarm state,
  and the full container list. Auto-refreshes every 2.5 s.

```bash
cd /opt/piserver/dashboard
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python3 app.py            # then open http://<pi-ip>:8000/
```

Run it as a service (as root, so it can execute the setup scripts):

```bash
sudo cp /opt/piserver/dashboard/piserver-dashboard.service /etc/systemd/system/
sudo systemctl enable --now piserver-dashboard
```

API docs: `http://<pi-ip>:8000/docs`. Key endpoints: `GET /api/steps`,
`POST /api/steps/{id}/run?confirm=true`, `POST /api/steps/run-all`,
`GET /api/steps/{id}` (live log), `/api/system`, `/api/containers`,
`/api/stacks`, `POST /api/stacks/{name}/{up|down|restart|pull}`.

Develop/test the dashboard off-Pi (uses a fake `PISERVER_HOME`):

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest dashboard/tests/ -q
```

## Maintenance

```bash
sudo python3 scripts/10_maintenance.py update   # pull + recreate images
sudo python3 scripts/10_maintenance.py backup   # tar appdata to /mnt/tank/backups
sudo python3 scripts/10_maintenance.py prune    # docker system prune
```
