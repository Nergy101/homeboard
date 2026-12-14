# Stacks (imported from nergy.space)

The 19 compose projects that were active (`docker compose ls` = running) on
the nergy.space VPS, copied from `/root/code/<name>/` on 2026-12-14.

## What was copied / excluded

- Copied: the compose file plus non-secret support files
  (`homepage/config/`, `muorg/muorg-server.toml`).
- Excluded: `.env` / `.env.bak*` files (all secrets), `*.bak*` / `*.vorige`
  backups, `data*` / `backups` / `beszel_*` / `letsencrypt` runtime dirs.
- Hardcoded secrets that were found in compose/config files were replaced
  with variable placeholders (`${UMAMI_APP_SECRET}`, `${BESZEL_TOKEN}`,
  `${RECAPTCHA_SECRET}`, ...) or `CHANGE_ME_*` strings in `muorg-server.toml`.
- Real values belong in `/opt/piserver/.env` on the Pi (see `.env.example`);
  `scripts/09_stacks.py` passes it via `--env-file` to every stack.
  Stacks that declare `env_file: .env` get an empty local `.env`
  (gitignored) so compose validation passes.

## Before running on the Pi

Several stacks use absolute VPS volume paths (e.g. `/tovedem/data`,
`/umami/db/data`, `/srv/...`). `09_stacks.py import` warns about this —
repoint them at paths that exist on the Pi (e.g. under `$APPS=/mnt/tank/appdata`)
before `up`.

## List

beszel, blog, dockhand, emo-kikkers, fitness-tracker, fitness-tracker-demo,
homepage, kuma, mistral-playground, muorg, nginx-proxy-manager,
pocketbase-retroranker, pocketbase-tovedem, portfolio, retroranker,
sessionplanner, tovedem, umami, watchtower
