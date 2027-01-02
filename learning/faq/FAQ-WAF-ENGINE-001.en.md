---
id: FAQ-WAF-ENGINE-001
title: "WAF engine: switching ModSecurity/Coraza, watcher and crash loop"
lang: en
audience: both
themes:
  - waf-engine
  - ModSecurity
  - Coraza
  - watcher
  - crash-loop
  - br_netfilter
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  Common issues when switching WAF engines: stale watcher state after restart,
  waf-waf crash loop, and missing br_netfilter module error.
  Each symptom has a specific root cause and recovery procedure.
---

# WAF engine: switching ModSecurity/Coraza, watcher and crash loop

## Symptom 1: watcher stuck on old engine

**Visible sign:** the UI shows engine A as active, but logs show engine B, or the selector does not change after confirmation.

**Cause:** the watcher cached the engine state before the restart. It does not re-read the configuration when the orchestrator restarts.

**Procedure:**

```bash
cd /home/waf-user/WAF-Playground
# Force-read the WAF engine state
docker exec waf-waf cat /var/waf-config/active-engine
# If the value does not match what the UI shows, restart the watcher
docker restart waf-backend
```

## Symptom 2: waf-waf container crash loop

**Visible sign:** `docker ps` shows `waf-waf` in `Restarting` state; logs repeat a rules loading error.

**Common cause:** missing or malformed rules configuration file in `/var/waf-config/`, or WAF image incompatible with the selected engine.

**Procedure:**

```bash
# View the last 50 lines of logs
docker logs waf-waf --tail=50

# If the config file is corrupt, check what's there
docker exec waf-waf ls /var/waf-config/

# Restart the full lab if config is otherwise consistent
bash start-v1.sh --targets juice-shop,dvwa
```

## Symptom 3: br_netfilter error at startup

**Visible sign:** `modprobe: FATAL: Module br_netfilter not found` or `iptables: No chain/target/match by that name` in waf-waf logs.

**Cause:** the `br_netfilter` kernel module is not loaded. This module is required for iptables rules to apply to packets transiting Docker bridges (specifically the `DOCKER-USER` chain).

**Procedure (on the VM, as root):**

```bash
sudo modprobe br_netfilter
# Make the module load persistent across reboots
echo 'br_netfilter' | sudo tee /etc/modules-load.d/br_netfilter.conf

# Verify the module is loaded
lsmod | grep br_netfilter
```

Restart the lab after loading the module.

## Switching WAF engines

Engine switching is done from the **WAF Engines** interface (/engines) or via the API:

```bash
# Check the active engine
curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool | grep engine

# Switch to Coraza
curl -sk -X PUT https://192.168.56.101/api/waf/config \
  -H 'Content-Type: application/json' \
  -d '{"engine": "coraza"}'
```

After each switch, verify in waf-waf logs that the new engine started correctly before launching a campaign.
