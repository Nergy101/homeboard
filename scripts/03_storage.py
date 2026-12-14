#!/usr/bin/env python3
"""Find the external drive, mount it at /mnt/tank persistently, create dirs."""
import os, subprocess, sys

TANK = "/mnt/tank"

def run(cmd, **kw):
    print(f"  $ {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    return subprocess.run(cmd, shell=isinstance(cmd, str),
                          check=True, text=True,
                          capture_output=True, **kw)

print("== 03 Storage setup ==")

# Pick the biggest non-root disk
r = run("lsblk -rno NAME,SIZE,TYPE,MOUNTPOINT")
best = None
for line in r.stdout.strip().splitlines():
    name, size, typ, *rest = line.split()
    if typ == "disk" and not rest:                       # not mounted
        if not name.startswith(("mmcblk", "nvme", "sd")) or best is None:
            if not name.startswith("mmcblk0"):          # skip the SD card
                best = f"/dev/{name}"
if best is None:
    sys.exit("No unmounted extra disk found. Plug in the drive and re-run.")

print(f"  -> using drive {best}")
print(f"""  NOTE: the next step FORMATS {best}. All data on it will be lost.
  Press Enter to format, Ctrl+C to abort.""")
input()

run(f"mkfs.ext4 -F {best}")
uuid = run(f"blkid -s UUID -o value {best}").stdout.strip()

os.makedirs(TANK, exist_ok=True)
fstab = open("/etc/fstab").read()
if uuid not in fstab:
    with open("/etc/fstab", "a") as f:
        f.write(f"UUID={uuid} {TANK} ext4 defaults,nofail 0 2\n")
run(["systemctl", "daemon-reload"])
run(["mount", "-a"])

# Folder structure
for d in ["appdata/plex", "appdata/pihole", "appdata/homeassistant",
          "media/movies", "media/tv", "media/music", "media/photos", "shares"]:
    os.makedirs(f"{TANK}/{d}", exist_ok=True)
run(["chown", "-R", "1000:1000", TANK])

print(f"\nDone. {best} mounted at {TANK}. Run 04_swarm.py next.")
