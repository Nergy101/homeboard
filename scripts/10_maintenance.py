#!/usr/bin/env python3
"""Maintenance: update images + restart stacks, backup appdata, prune.

Usage:
  sudo python3 10_maintenance.py update
  sudo python3 10_maintenance.py backup
  sudo python3 10_maintenance.py prune
"""
import os, subprocess, sys, tarfile, time

STACKS = "/opt/piserver/stacks"
APPS = "/mnt/tank/appdata"
BACKUPS = "/mnt/tank/backups"
SERVICES = ["pihole", "plex", "homeassistant"]

def compose_file(d):
    for n in ("compose.yaml", "compose.yml", "docker-compose.yaml",
              "docker-compose.yml"):
        p = os.path.join(d, n)
        if os.path.exists(p):
            return p
    return None

def update():
    print("==> Updating core services")
    for svc in SERVICES:
        d = f"/opt/{svc}"
        cf = compose_file(d)
        if cf:
            subprocess.run(["docker", "compose", "--env-file",
                           "/opt/piserver/.env", "-f", cf, "pull"], check=False)
            subprocess.run(["docker", "compose", "--env-file",
                           "/opt/piserver/.env", "-f", cf, "up", "-d"], check=False)
    print("==> Updating stacks")
    for name in sorted(os.listdir(STACKS)):
        cf = compose_file(os.path.join(STACKS, name))
        if cf:
            subprocess.run(["docker", "compose", "--env-file",
                           "/opt/piserver/.env", "-p", name,
                           "-f", cf, "pull"], check=False)
            subprocess.run(["docker", "compose", "--env-file",
                           "/opt/piserver/.env", "-p", name,
                           "-f", cf, "up", "-d"], check=False)

def backup():
    os.makedirs(BACKUPS, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M")
    out = f"{BACKUPS}/appdata-{stamp}.tar.gz"
    print(f"==> Backing up {APPS} -> {out}")
    with tarfile.open(out, "w:gz") as tar:
        tar.add(APPS, arcname="appdata")
    # keep last 10
    files = sorted(f for f in os.listdir(BACKUPS) if f.startswith("appdata-"))
    for old in files[:-10]:
        os.remove(f"{BACKUPS}/{old}")
    print("    done (keeps the last 10 backups)")

def prune():
    print("==> Pruning unused docker data")
    subprocess.run(["docker", "system", "prune", "-f"], check=False)

{"update": update, "backup": backup, "prune": prune}[
    sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
]()
