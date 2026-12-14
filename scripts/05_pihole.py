#!/usr/bin/env python3
"""Deploy Pi-hole via docker compose."""
import os, subprocess

DIR = "/opt/pihole"

COMPOSE = """services:
  pihole:
    image: pihole/pihole:latest
    container_name: pihole
    hostname: pihole
    environment:
      TZ: ${TZ}
      WEBPASSWORD: ${PIHOLE_WEBPASSWORD}
      FTLCONF_webserver_api_password: ${PIHOLE_WEBPASSWORD}
    volumes:
      - ${APPS}/pihole:/etc/pihole
    ports:
      - "53:53/tcp"
      - "53:53/udp"
      - "8080:80/tcp"
    restart: unless-stopped
"""

print("== 05 Pi-hole ==")
os.makedirs(DIR, exist_ok=True)
open(f"{DIR}/compose.yaml", "w").write(COMPOSE)

subprocess.run(["docker", "compose", "--env-file", "/opt/piserver/.env",
               "-f", f"{DIR}/compose.yaml", "up", "-d"], check=True)

print("""
Done. Two things left (manual, one-time):
  1. In your ROUTER: set the DHCP DNS server to this Pi's IP.
     Now every device in the house uses Pi-hole.
  2. Open http://<pi-ip>:8080/admin and log in.
  3. Optional but recommended: add Unbound as upstream DNS later.
""")
