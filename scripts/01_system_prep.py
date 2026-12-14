#!/usr/bin/env python3
"""System prep: update, install base packages, free port 53, set hostname."""
import subprocess, sys

HOSTNAME = "piserver"   # change if you like

def run(cmd, **kw):
    print(f"  $ {' '.join(cmd)}")
    subprocess.run(cmd, check=True, **kw)

print("== 01 System prep ==")

# Base packages
run(["apt-get", "update", "-y"])
run(["apt-get", "upgrade", "-y"])
run(["apt-get", "install", "-y", "git", "curl", "wget", "htop",
     "samba-common", "ntfs-3g", "exfat-fuse", "exfatprogs"])

# Hostname
run(["hostnamectl", "set-hostname", HOSTNAME])

# Free port 53 for Pi-hole if systemd-resolved is holding it
r = subprocess.run(["ss", "-ltnup"], capture_output=True, text=True)
if ":53 " in r.stdout and "systemd-resolved" in r.stdout:
    print("  -> systemd-resolved is using port 53, disabling stub listener")
    conf = "/etc/systemd/resolved.conf"
    text = open(conf).read()
    text = text.replace("#DNSStubListener=yes", "DNSStubListener=no")
    text = text.replace("DNSStubListener=yes", "DNSStubListener=no")
    if "DNSStubListener=no" not in text:
        text += "\nDNSStubListener=no\n"
    open(conf, "w").write(text)
    run(["systemctl", "restart", "systemd-resolved"])
else:
    print("  -> port 53 is free (good)")

print("\nDone. If the kernel was upgraded, reboot now: sudo reboot")
