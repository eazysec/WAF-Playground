---
id: FAQ-DEPLOY-001
title: "Starting the lab: start-v1.sh and environment variables"
lang: en
audience: both
themes:
  - deploy
  - start-v1.sh
  - config.env
  - VM_IP
  - PLAYGROUND_ACTIVE_TARGETS
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  start-v1.sh is the only authorised entry point to start the lab.
  It requires --targets and reads config.env to inject environment
  variables (VM_IP, PLAYGROUND_ACTIVE_TARGETS, etc.).
  Calling docker compose directly without going through start-v1.sh
  leaves targets disconnected from WAF networks, causing 502 errors.
---

# Starting the lab: start-v1.sh and environment variables

## Common symptoms

- **502 Bad Gateway** errors on targets (Juice Shop, DVWA).
- Target missing from the selector in the Playground or Campaigns UI.
- The WAF receives no traffic even though containers are started.
- `VM_IP` variable not found in backend logs.

## Root cause

`docker compose up` called directly (without `start-v1.sh`) does not load `config.env` or the target compose files. Targets do not join the WAF Docker networks, making their addresses unreachable from the WAF container.

## Correct procedure

```bash
# 1. Verify config.env exists and contains VM_IP
cat /home/waf-user/WAF-Playground/exploitation/config.env

# 2. Start the lab using the official script
cd /home/waf-user/WAF-Playground
bash start-v1.sh --targets juice-shop,dvwa
```

The `--targets` parameter is **required**. Without it, the script exits with an explicit error.

## Required environment variables

| Variable | Source | Purpose |
|---|---|---|
| `VM_IP` | `config.env` | VM IP address, injected into frontend and backend |
| `PLAYGROUND_ACTIVE_TARGETS` | `config.env` or `.env` | List of targets visible in the UI |
| `WAF_COMPOSE_PROJECT` | `config.env` | Docker Compose project name (default: `waf`) |

If `config.env` is missing or does not contain `VM_IP`, create or update the file:

```bash
cat /home/waf-user/WAF-Playground/exploitation/config.env.example \
  > /home/waf-user/WAF-Playground/exploitation/config.env
# Replace 0.0.0.0 with the actual VM IP
sed -i 's/VM_IP=0.0.0.0/VM_IP=192.168.56.101/' \
  /home/waf-user/WAF-Playground/exploitation/config.env
```

## Verification

```bash
# Targets must appear in the WAF Docker networks
docker network inspect waf_waf-juice-shop-net | grep -E "Name|IPv4"
```

If a target is not in the network, restart it with `start-v1.sh --targets <target>`.

## Notes

- `start-v1.sh` requires a `.env` file at the project root. This file is generated automatically by the script on each call. Do not edit it manually.
- On the VM, always work in `/home/waf-user/WAF-Playground/`, never in a local copy.
