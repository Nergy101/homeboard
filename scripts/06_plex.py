#!/usr/bin/env python3
"""Deploy Plex Media Server via docker compose."""
import os, subprocess, sys

DIR = "/opt/plex"

COMPOSE = """services:
  plex:
    image: lscr.io/linuxserver/plex:latest
    container_name: plex
    network_mode: host
    environment:
      - PUID=1000
      - PGID=1000
      - TZ=${TZ}
      - VERSION=docker
      - PLEX_CLAIM=${PLEX_CLAIM}
    volumes:
      - ${APPS}/plex:/config
      - ${TANK}/media:/data/media
    restart: unless-stopped
"""

print("== 06 Plex ==")
envfile = dict(l.strip().split("=", 1) for l in open("/opt/piserver/.env")
              if "=" in l and not l.startswith("#"))
if not envfile.get("PLEX_CLAIM", "").strip():
    sys.exit("PLEX_CLAIM is empty in /opt/piserver/.env. "
             "Get a fresh token at https://www.plex.tv/claim and re-run.")

os.makedirs(DIR, exist_ok=True)
open(f"{DIR}/compose.yaml", "w").write(COMPOSE)

subprocess.run(["docker", "compose", "--env-file", "/opt/piserver/.env",
               "-f", f"{DIR}/compose.yaml", "up", "-d"], check=True)

print("""
Done. Open http://<pi-ip>:32400/web, sign in with your Plex account,
  then add libraries: /data/media/movies, /data/media/tv, etc.
Note: the Pi has no hardware transcoding, so prefer Direct Play/Direct Stream
  (works fine for most clients; a Pi 5 handles a couple of 1080p streams).
""")
