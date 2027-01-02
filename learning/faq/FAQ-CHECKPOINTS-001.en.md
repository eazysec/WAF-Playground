---
id: FAQ-CHECKPOINTS-001
title: "Checkpoints: stale state and non-functional waf CLI on the VM"
lang: en
audience: admin
themes:
  - checkpoints
  - CLI
  - venv
  - waf-config
  - Python
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  2 separate issues with checkpoints: GET /api/waf/config may return stale
  config after a WAF restart; the waf CLI may be non-functional on the VM
  if the Python venv does not match the system interpreter (3.12 vs 3.13).
---

# Checkpoints: stale state and non-functional waf CLI on the VM

## Issue 1: GET /api/waf/config returns stale configuration

**Symptom:** after restarting the lab, `GET /api/waf/config` returns the old WAF engine or rules value, even though the WAF was reconfigured.

**Cause:** the active configuration is read from the Docker volume `/var/waf-config/`. If the volume was recreated or the config file was manually modified outside the API, the backend may read a stale value at startup.

**Verification:**

```bash
# Actual content of the WAF config file
docker exec waf-waf cat /var/waf-config/active-engine

# Value returned by the API
curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool | grep engine
```

If the 2 values don't match, force resynchronisation:

```bash
# Restart the backend to reload config from the volume
docker restart waf-backend
sleep 5
curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool | grep engine
```

## Issue 2: waf CLI non-functional on the VM

**Symptom:** the `waf` command in the VM terminal returns a Python error (e.g. `ModuleNotFoundError`, `SyntaxError`, or `No module named pip`).

**Common cause:** the CLI Python venv uses Python 3.12, but the VM system interpreter is Python 3.13 (or vice versa). A venv is tied to a specific interpreter version and is not portable across minor versions.

**Diagnosis:**

```bash
# System interpreter version
python3 --version

# Version used by the CLI venv
/home/waf-user/.venv/bin/python --version 2>/dev/null || echo "venv absent"

# Actual path of the waf command
which waf
cat $(which waf) | head -5
```

**Fix:** recreate the venv with the current system interpreter.

```bash
cd /home/waf-user/WAF-Playground

# Remove the old venv
rm -rf /home/waf-user/.venv

# Recreate with the current interpreter
python3 -m venv /home/waf-user/.venv

# Install CLI dependencies
/home/waf-user/.venv/bin/pip install -e ./src/waf_sdk/

# Verify
waf --version
```

## Checking a checkpoint's state

```bash
# List recorded checkpoints
curl -sk https://192.168.56.101/api/checkpoints | python3 -m json.tool | grep -E "id|name|created"
```

A checkpoint captures the full lab state (active engine, rules, scenarios). If the state shown in the UI does not match reality, apply the procedures above before creating a new checkpoint.
