#!/usr/bin/env python3
"""Install Samba (native, more reliable than in Docker for a NAS) and
create a password-protected share of /mnt/tank/shares."""
import os, subprocess, sys

CONF = "/etc/samba/smb.conf"
SHARE = """
[tank]
   path = /mnt/tank/shares
   browseable = yes
   read only = no
   valid users = SMB_USER
   create mask = 0664
   directory mask = 0775
"""

def run(cmd, **kw):
    print(f"  $ {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    return subprocess.run(cmd, shell=isinstance(cmd, str),
                          check=True, text=True, capture_output=True, **kw)

print("== 08 Samba NAS ==")

envfile = dict(l.strip().split("=", 1) for l in open("/opt/piserver/.env")
              if "=" in l and not l.startswith("#"))
smb_user, smb_pw = envfile["SMB_USER"], envfile["SMB_PASSWORD"]

run(["apt-get", "install", "-y", "samba"])

# Back up original config once
if not os.path.exists(CONF + ".orig"):
    run(["cp", CONF, CONF + ".orig"])

# Append our share if not already there
if "[tank]" not in open(CONF).read():
    with open(CONF, "a") as f:
        f.write(SHARE.replace("SMB_USER", smb_user))

# Create system user if missing, then set the Samba password non-interactively
if run(f"id {smb_user}").returncode != 0:
    run(["useradd", "-M", "-s", "/usr/sbin/nologin", smb_user])
run(["smbpasswd", "-x", smb_user])
subprocess.run(["smbpasswd", "-a", "-s", smb_user],
               input=f"{smb_pw}\n{smb_pw}\n", text=True, check=True)

run(["systemctl", "enable", "--now", "smbd"])

print(f"""
Done. From any PC on the network:  \\\\<pi-ip>\\tank
  user: {smb_user}
To also expose media read-only, duplicate the [tank] block with:
  path = /mnt/tank/media   read only = yes
""")
