# homeboard — Raspberry Pi 5 home server

Script-driven setup + web dashboard for a single Raspberry Pi 5 (16 GB RAM
recommended), Raspberry Pi OS Lite 64-bit (Bookworm). Sets up Plex, Pi-hole,
Home Assistant, a Samba NAS share, Docker, arbitrary compose stacks imported
from the nergy.space VPS, and a FastAPI dashboard on top.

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
├── stacks/                 # compose stacks imported from nergy.space (19)
│   ├── README.md           # what was imported + the volume-path caveat
│   └── <name>/compose…     # secrets stripped; values come from .env
└── dashboard/              # FastAPI app + vanilla JS frontend (static/)
    ├── app.py
    ├── static/             # index.html / style.css / app.js
    └── tests/
```

On the Pi this repo lives at `/opt/piserver/`. Service compose files are
written by the scripts into `/opt/<service>/compose.yaml`; imported stacks
live in `/opt/piserver/stacks/<name>/`.

## 1. Prepare the Pi

1. Flash Raspberry Pi OS Lite 64-bit (Bookworm) to an SD/SSD, enable SSH in
   Raspberry Pi Imager, set hostname `piserver`.
2. Boot, reserve a static IP on the router (the `.env.example` assumes
   `192.168.1.10` — adjust `PI_IP`).
3. Attach the external drive that will become `/mnt/tank`.
4. Copy this repo to the Pi:
   ```bash
   sudo mkdir -p /opt/piserver
   # from your laptop: scp -r homeboard/* pi@<pi-ip>:/tmp/ then
   sudo mv /tmp/homeboard/* /opt/piserver/   # (scripts/, stacks/, dashboard/)
   ```

## 2. Configure secrets (never commit these)

```bash
sudo cp /opt/piserver/.env.example /opt/piserver/.env
sudo nano /opt/piserver/.env
```

Fill in `TZ`, `PI_IP`, `LAN_CIDR`, `PIHOLE_WEBPASSWORD`, `PLEX_CLAIM` (fresh
token from https://www.plex.tv/claim, valid ~4 min), `SMB_USER`, `SMB_PASSWORD`,
and the stack variables (`UMAMI_APP_SECRET`, `UMAMI_POSTGRES_PASSWORD`,
`BESZEL_TOKEN`, `RECAPTCHA_SECRET`, `RECAPTCHA_PUB_SECRET`, `SITE_PASSWORD`,
`SITE_URL`, `SESSION_SECRET`, `KIKKER_CODE`, `DEAPI_API_KEY`, `FAL_KEY`,
`VAPID_*`, `PORT`). All stack compose files reference these via `${VAR}` —
no secrets live in the repo. Stacks that declare `env_file: .env` have an
empty placeholder `.env` in their folder (gitignored); real values are
injected via `--env-file /opt/piserver/.env` by `09_stacks.py`.

## 3. Run the setup (in order)

```bash
cd /opt/piserver
sudo python3 scripts/00_preflight.py
sudo python3 scripts/01_system_prep.py   # reboot if the kernel upgraded
sudo python3 scripts/02_install_docker.py # re-login afterwards
sudo python3 scripts/03_storage.py       # DESTRUCTIVE: formats the tank drive
sudo python3 scripts/04_swarm.py
sudo python3 scripts/05_pihole.py        # then point the router DNS at the Pi
sudo python3 scripts/06_plex.py          # needs a fresh PLEX_CLAIM in .env
sudo python3 scripts/07_homeassistant.py
sudo python3 scripts/08_samba.py
sudo python3 scripts/09_stacks.py up
```

Or drive all of it from the dashboard (below) — same scripts, with live logs.

## 4. Fix stack volume paths before `up`

Several imported stacks use **absolute VPS paths** (e.g. `/tovedem/data`,
`/umami/db/data`, `/srv/...`). On the Pi these must live under the tank:
repoint them to `/mnt/tank/appdata/<stack>/...` in each
`stacks/<name>/compose.yaml` first. `09_stacks.py` prints a warning about
this on import. Then:

```bash
sudo python3 scripts/09_stacks.py status
sudo python3 scripts/09_stacks.py up            # all stacks
sudo python3 scripts/09_stacks.py up muorg     # one stack
```

If you add more compose projects later:
`sudo python3 scripts/09_stacks.py import /path/with/compose-projects`.

## 5. Dashboard (web UI + API)

Dark "homeboard" UI served by FastAPI: stat strip (CPU temp, tank, RAM,
Pi-hole), tabs for Overview (services, Pi-hole 24h chart, system, Pi-hole
summary, maintenance), Setup (all 11 steps with run/re-run, destructive
confirm, ▶ Run all pending, streaming log), and Stacks & containers
(up/down/restart/pull per stack, container list). Auto-refreshes 2.5 s.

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

### Local development / demo mode (off-Pi)

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest dashboard/tests/ -q        # uses a fake PISERVER_HOME

# realistic fake Pi on your laptop:
PISERVER_DEMO=1 PISERVER_HOME=/tmp/hb-demo uvicorn app:app --port 8000
# -> simulated cpu temp / RAM / uptime / 13 containers / Pi-hole 24h chart
#    and summary; steps 00-09 show done. Without PISERVER_DEMO the app probes
#    the real host and /api/pihole* return 404 (UI shows "no data").
```

### API

`http://<pi-ip>:8000/docs` — key endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /api/steps` | all 11 setup steps with status/last run |
| `GET /api/steps/{id}` | live log of a step |
| `POST /api/steps/{id}/run?action=&confirm=` | run one step (03 needs `confirm=true`) |
| `POST /api/steps/run-all?confirm=` | run all pending in order |
| `GET /api/system` | hostname, ip, cpu temp, RAM, tank, swarm, uptime |
| `GET /api/services` + `POST /api/services/{plex\|pihole\|homeassistant\|samba}/restart` | core services |
| `GET /api/containers` | all containers (+ compose project label) |
| `GET /api/stacks` + `POST /api/stacks/{name}/{up\|down\|restart\|pull}` | compose stacks |
| `GET /api/pihole24h`, `GET /api/pihole/summary` | Pi-hole chart/summary (demo only for now) |

## Services

| Service | Port | Access |
|---|---|---|
| Plex | 32400 | `http://<pi-ip>:32400/web` |
| Pi-hole | 8080 | `http://<pi-ip>:8080/admin` |
| Home Assistant | 8123 | `http://<pi-ip>:8123` |
| NAS (Samba) | 445 | `\\<pi-ip>\tank` |
| Dashboard API | 8000 | `http://<pi-ip>:8000/docs` |

## Imported stacks (from nergy.space)

beszel, blog, dockhand, emo-kikkers, fitness-tracker, fitness-tracker-demo,
homepage, kuma, mistral-playground, muorg, nginx-proxy-manager,
pocketbase-retroranker, pocketbase-tovedem, portfolio, retroranker,
sessionplanner, tovedem, umami, watchtower — see `stacks/README.md`.

## Maintenance

```bash
sudo python3 scripts/10_maintenance.py update   # pull + recreate images
sudo python3 scripts/10_maintenance.py backup   # tar appdata to /mnt/tank/backups
sudo python3 scripts/10_maintenance.py prune    # docker system prune
```

(or the Maintenance card on the dashboard Overview tab.)
