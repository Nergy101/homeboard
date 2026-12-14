#!/usr/bin/env python3
"""Install Docker Engine + compose plugin, configure log rotation."""
import json, os, subprocess, sys

def run(cmd, **kw):
    print(f"  $ {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    subprocess.run(cmd, shell=isinstance(cmd, str), check=True, **kw)

print("== 02 Docker install ==")

if subprocess.run(["bash", "-lc", "command -v docker"],
                  capture_output=True).returncode == 0:
    print("  -> Docker already installed, skipping")
else:
    run("curl -fsSL https://get.docker.com | sh")

# Saner defaults: log rotation so containers don't fill the disk
os.makedirs("/etc/docker", exist_ok=True)
daemon = {"log-driver": "local",
          "log-opts": {"max-size": "10m", "max-file": "3"}}
with open("/etc/docker/daemon.json", "w") as f:
    json.dump(daemon, f, indent=2)
run(["systemctl", "restart", "docker"])

# Let your normal user use docker without sudo (re-login to take effect)
user = os.environ.get("SUDO_USER") or os.environ.get("USER")
run(["usermod", "-aG", "docker", user])

run(["docker", "--version"])
run(["docker", "compose", "version"])

print("\nDone. Log out and back in (for the docker group), then run 03_storage.py")
