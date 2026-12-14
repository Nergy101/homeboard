#!/usr/bin/env python3
"""Manage compose stacks in /opt/piserver/stacks/<name>/.

Usage:
  sudo python3 09_stacks.py import /path/with/your/compose-projects
  sudo python3 09_stacks.py up            # start/update all stacks
  sudo python3 09_stacks.py up myapp      # one stack
  sudo python3 09_stacks.py down [name]   # stop all / one
  sudo python3 09_stacks.py status
"""
import os, shutil, subprocess, sys

STACKS = "/opt/piserver/stacks"
COMPOSE_NAMES = ("compose.yaml", "compose.yml", "docker-compose.yaml",
                 "docker-compose.yml")

def stacks():
    if not os.path.isdir(STACKS):
        return []
    return sorted(d for d in os.listdir(STACKS)
                  if any(os.path.exists(f"{STACKS}/{d}/{n}") for n in COMPOSE_NAMES))

def compose_cmd(name, *args):
    d = f"{STACKS}/{name}"
    compose_file = next(n for n in COMPOSE_NAMES if os.path.exists(f"{d}/{n}"))
    return ["docker", "compose", "--env-file", "/opt/piserver/.env",
            "-p", name, "-f", f"{d}/{compose_file}", *args]

def do_import(src):
    src = os.path.abspath(src)
    count = 0
    for root, dirs, files in os.walk(src):
        for n in COMPOSE_NAMES:
            if n in files:
                name = os.path.basename(root.rstrip("/")) or "stack"
                dest = f"{STACKS}/{name}"
                os.makedirs(dest, exist_ok=True)
                shutil.copy2(os.path.join(root, n), dest)
                # bring .env and other support files along
                for f in os.listdir(root):
                    if f != n and f.endswith((".env", ".yml", ".yaml", ".conf")):
                        if os.path.isfile(os.path.join(root, f)):
                            shutil.copy2(os.path.join(root, f), dest)
                print(f"  imported stack: {name}")
                count += 1
                dirs[:] = []   # don't descend into a found stack
        # skip noise
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
    print(f"Imported {count} stacks into {STACKS}")
    print("WARNING: check each stack for volume paths that do not exist on the Pi.")

def do_up(names):
    for s in (names or stacks()):
        print(f"--> up: {s}")
        subprocess.run(compose_cmd(s, "up", "-d", "--remove-orphans"), check=False)

def do_down(names):
    for s in (names or stacks()):
        print(f"--> down: {s}")
        subprocess.run(compose_cmd(s, "down"), check=False)

def do_status():
    for s in stacks():
        r = subprocess.run(compose_cmd(s, "ps", "--format",
                           "table {{.Name}}\t{{.Status}}"),
                           capture_output=True, text=True)
        print(f"== {s} ==")
        print(r.stdout.strip() or "  (no containers)")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    args = sys.argv[2:]
    {"import": lambda: do_import(args[0]) if args else sys.exit("import needs a source path"),
     "up":    lambda: do_up(args),
     "down":  lambda: do_down(args),
     "status": do_status}[cmd]()
