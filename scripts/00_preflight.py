#!/usr/bin/env python3
"""Pre-flight checks: verify this Pi is ready to become a server."""
import os, platform, shutil, sys

def ok(msg):   print(f"  [OK]   {msg}")
def warn(msg): print(f"  [WARN] {msg}")
def fail(msg): print(f"  [FAIL] {msg}"); sys.exit(1)

print("== Raspberry Pi Server pre-flight ==")

if platform.machine() != "aarch64":
    fail("Not a 64-bit OS. Reflash with Raspberry Pi OS Lite 64-bit.")

ok(f"Architecture: {platform.machine()}")

mem = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
gb = mem / 1024**3
(ok if gb >= 3.5 else warn)(f"RAM: {gb:.1f} GB")

root = shutil.disk_usage("/")
(ok if root.free / 1024**3 > 8 else warn)(f"OS disk free: {root.free / 1024**3:.1f} GB")

with open("/proc/device-tree/model") as f:
    model = f.read().replace("\x00", "")
print(f"  Model: {model}")

if shutil.which("docker"):
    warn("Docker already installed (fine, step 02 will skip/upgrade).")
if not os.path.exists("/opt/piserver/.env"):
    warn("/opt/piserver/.env missing - create it before running the service scripts.")

print("\nPre-flight done. Fix any [FAIL]/[WARN] items, then run 01_system_prep.py")
