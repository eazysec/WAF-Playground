---
id: FAQ-WATCHDOG-001
title: "Watchdog: DEGRADED state, SQLite permissions and UNKNOWN isolation"
lang: en
audience: admin
domain: Observability
topics:
  - watchdog
  - health state
  - network isolation
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  The watchdog monitors WAF container health. Three common issues:
  DEGRADED state without a visible explanation, SQLite permissions error
  (GV-10, fix with chmod 600), and UNKNOWN isolation after redeployment.
---

# Watchdog: DEGRADED state, SQLite permissions and UNKNOWN isolation

## The watchdog and its role

The watchdog is a process running inside the backend container. It periodically checks that:

- The WAF container responds on its health port.
- Target containers are reachable from the WAF network.
- The SQLite observations database is accessible for read/write.

Its state is visible on the dashboard (`/`) and in health indicators.

## DEGRADED state

**Symptom:** the watchdog shows `DEGRADED` on the dashboard, often without an explicit error message.

**Possible causes:**

1. **SQLite permissions (GV-10):** the observations database has incorrect permissions (e.g. 644 instead of 600). The watchdog cannot write.
2. **WAF container unreachable:** `waf-waf` is restarting or on a different network.
3. **Health timeout:** the check exceeded its deadline because the WAF was busy (load spike).

**Diagnosis:**

```bash
# View watchdog logs in the backend
docker logs waf-backend --tail=100 | grep -i watchdog

# Check SQLite database permissions
docker exec waf-backend ls -la /data/backend/*.db
```

## Fixing SQLite permissions (GV-10)

If permissions are incorrect (showing `rw-r--r--` or `rw-rw-r--`):

```bash
docker exec waf-backend chmod 600 /data/backend/observations.db
# Or, if the file has a different name
docker exec waf-backend ls /data/backend/
docker exec waf-backend chmod 600 /data/backend/<name>.db
```

Restart the backend after the fix:

```bash
docker restart waf-backend
```

## UNKNOWN isolation after deployment

**Symptom:** after a redeployment or lab restart, the WAF isolation indicator shows `UNKNOWN` for several minutes.

**Cause:** the watchdog needs a full measurement cycle (a few minutes) to establish the isolation state. This is not an error — it is a normal transitional state.

**Procedure:** wait 2 to 5 minutes. If the state remains `UNKNOWN` after 5 minutes:

```bash
# Verify that containers required for isolation testing are reachable
docker exec waf-backend ping -c 1 waf-waf
docker exec waf-backend ping -c 1 waf-juice-shop-baseline
```

If a container does not respond, restart it with `start-v1.sh`.

## Restarting the watchdog alone

The watchdog is embedded in the backend process. There is no command to restart it independently. To force a new cycle:

```bash
docker restart waf-backend
```

After restart, the first watchdog state is available within 30 to 60 seconds.
