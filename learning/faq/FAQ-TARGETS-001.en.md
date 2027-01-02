---
id: FAQ-TARGETS-001
title: "Targets: bind mounts, DNS, and active targets"
lang: en
audience: both
themes:
  - targets
  - bind-mount
  - DNS
  - PLAYGROUND_ACTIVE_TARGETS
  - start-v1.sh
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  Targets (Juice Shop, DVWA) are configured via bind mounts, not image rebuilds.
  Container DNS resolution is lazy: wait a few seconds after startup before
  launching a campaign. PLAYGROUND_ACTIVE_TARGETS controls which targets
  are visible in the interface.
---

# Targets: bind mounts, DNS, and active targets

## How targets work

Each target (e.g. Juice Shop) is a Docker container. Its configuration (ports, environment variables) is defined in a specific compose file loaded by `start-v1.sh`. Target application code files are mounted via **bind mounts** from `targets/` into the containers, without image rebuilds.

**Direct consequence:** if you modify a file in `targets/`, the change is immediately visible in the container (no rebuild required). However, if you add or remove a Python/Node.js module, you must rebuild the image.

## Target not visible in the UI

**Symptom:** a started target does not appear in the Playground or Campaigns selector.

**Cause:** `PLAYGROUND_ACTIVE_TARGETS` does not contain the target name, or the target is not in the WAF Docker network.

**Verification and fix:**

```bash
# View declared active targets
grep PLAYGROUND_ACTIVE_TARGETS /home/waf-user/WAF-Playground/exploitation/config.env

# Restart with the correct targets
bash start-v1.sh --targets juice-shop,dvwa
```

Each target name in `--targets` must match exactly the keys declared in `targets.yml`.

## DNS error (lazy resolution)

**Symptom:** the first request to a target fails with a connection error, then works.

**Cause:** Docker's internal DNS (resolver at `127.0.0.11`) may take a few seconds to resolve the name of a freshly started container.

**Procedure:** wait 5 to 10 seconds after startup before launching a campaign or Playground shot. If the issue persists, verify the target container is in the correct network:

```bash
docker network inspect waf_waf-juice-shop-net | grep -A5 "Containers"
```

## Modifying a target's configuration

Targets are defined in `targets.yml` at the project root. This file is bind-mounted read-only in the backend. After a change:

1. Validate YAML syntax: `python3 -c "import yaml; yaml.safe_load(open('targets.yml'))"`
2. Restart the backend to reload the configuration: `docker restart waf-backend`

## Rebuilding a target image

If you added a Python or Node.js dependency to target code:

```bash
# Identify the target image name
docker inspect waf-target | grep Image

# Rebuild the image (from the project root)
docker build -t playground-target:latest ./targets/
```

After rebuilding, restart with `start-v1.sh --targets <target>`.
