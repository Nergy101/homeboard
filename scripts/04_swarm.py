#!/usr/bin/env python3
"""Initialize Docker Swarm on this Pi (single manager node)."""
import os, subprocess

def run(cmd, **kw):
    print(f"  $ {' '.join(cmd)}")
    return subprocess.run(cmd, check=True, text=True,
                          capture_output=True, **kw)

print("== 04 Docker Swarm ==")

r = run(["docker", "info", "--format", "{{.Swarm.LocalManagers}}"])
if r.stdout.strip() != "0":
    print("  -> already part of a swarm, skipping init")
else:
    env = {}
    envfile = {}
    for line in open("/opt/piserver/.env"):
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            envfile[k.strip()] = v.strip()
    ip = envfile.get("PI_IP", "")
    run(["docker", "swarm", "init", "--advertise-addr", ip])

# Label the node (useful for placement constraints later)
run(["docker", "node", "update", "--label-add",
     "role=manager-hardware=true", "self"])

run(["docker", "node", "ls"])

# Save the worker join command for when you add more Pis
token = run(["docker", "swarm", "join-token", "-q", "worker"]).stdout.strip()
env_ip = envfile.get("PI_IP", "<pi-ip>")
with open("/opt/piserver/swarm-join.txt", "w") as f:
    f.write(f"docker swarm join --token {token} {env_ip}:2377\n")

print("\nDone. Worker join command saved to /opt/piserver/swarm-join.txt")
print("Note: docker compose stacks still work normally alongside swarm.")
