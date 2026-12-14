#!/usr/bin/env python3
"""Deploy Home Assistant Container via docker compose."""
import os, subprocess

DIR = "/opt/homeassistant"

COMPOSE = """services:
  homeassistant:
    container_name: homeassistant
    image: ghcr.io/home-assistant/home-assistant:stable
    environment:
      - TZ=${TZ}
    volumes:
      - ${APPS}/homeassistant:/config
      - /etc/localtime:/etc/localtime:ro
      - /run/dbus:/run/dbus:ro
    network_mode: host
    privileged: true
    restart: unless-stopped
"""

print("== 07 Home Assistant ==")
os.makedirs(DIR, exist_ok=True)
open(f"{DIR}/compose.yaml", "w").write(COMPOSE)

subprocess.run(["docker", "compose", "--env-file", "/opt/piserver/.env",
               "-f", f"{DIR}/compose.yaml", "up", "-d"], check=True)

print("""
Done. Open http://<pi-ip>:8123 and follow onboarding.
Note: Home Assistant *Container* has no add-on store. Add-ons (like Mosquitto,
  Zigbee2MQTT) can be run as separate containers from /opt/piserver/stacks/.
""")
