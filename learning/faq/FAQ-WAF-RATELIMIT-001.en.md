---
id: FAQ-WAF-RATELIMIT-001
title: "My ip.* ModSecurity rule never blocks, even after 6 attempts"
lang: en
audience: learner
domain: WAF
topics:
  - ModSecurity 3.x
  - rate limiting
  - ip.* collections
  - Rule Lab
status: DRAFT
summary: >
  In ModSecurity 3.x (libmodsecurity3) with the nginx connector, the ip.* collection does
  not persist between requests. setvar:ip.auth_fail=+1 increments the counter for the current
  transaction, then memory is released. The rule checking @gt 5 always reads 1, never 6.
  This is a libmodsecurity3 limitation, not a syntax error.
---

# My ip.* ModSecurity rule never blocks, even after 6 attempts

## Symptom

You have applied this custom_fragment via the Rule Lab:

```
SecRule REQUEST_URI "@contains /lab/auth/login" "id:8002,phase:2,pass,nolog,chain"
  SecRule REQUEST_METHOD "@streq POST" "setvar:ip.auth_fail=+1,expirevar:ip.auth_fail=60"
SecRule ip.auth_fail "@gt 5" "id:8003,phase:1,deny,status:429,log,msg:'Brute force WAF'"
```

`in_sync=true` in the Rule Lab. `z-93-custom.conf` is written on the WAF. But all POST
`/lab/auth/login` requests return HTTP 200, even after 10, 20, 30 attempts. Rule 8003 never
triggers.

## Cause

**libmodsecurity3 (ModSecurity 3.x) limitation:** the `ip.*` collection does not persist between
transactions in the nginx connector. ModSecurity 2.x (Apache) stored collections in shared APR
memory between processes, allowing counters to survive across requests. This mechanism is not
implemented in libmodsecurity3.

`setvar:ip.auth_fail=+1` writes the counter to the current transaction's memory. When the
transaction ends, that memory is released. The next transaction starts from zero. The `@gt 5`
rule therefore always reads 1 (or 0 depending on the phase), never 6.

This behavior is confirmed experimentally in this lab. There is no syntax error: `nginx -t`
passes, rules are loaded, but the counter does not accumulate.

## What you can observe

In WAF logs:

```bash
docker exec waf-waf cat /opt/owasp-crs/rules/z-93-custom.conf
# Rules 8002 and 8003 are present

docker logs waf-waf 2>&1 | grep "8003\|Brute force"
# No output — rule 8003 never triggers
```

## Working alternatives

**1. Nginx `limit_req_zone` (recommended for nginx):**

```nginx
# In the http{} block:
limit_req_zone $binary_remote_addr zone=auth:10m rate=5r/m;

# In the location block:
limit_req zone=auth burst=2 nodelay;
limit_req_status 429;
```

This approach stores counters in nginx shared memory (persistent across workers, not across
restarts). It is the standard rate limiting mechanism for nginx. It cannot be configured via
the Rule Lab (it belongs to the `http{}` block).

**2. ModSecurity 2.x with Apache:** `setvar:ip.*` works because Apache uses shared APR memory
for collections. The same rule would be operational on Apache + ModSec 2.x.

**3. External solution: fail2ban, Redis, or dynamic network rule:** for real production rate
limiting in multi-instance setups, you need external shared storage.

## Pedagogical note

This limitation is the central lesson of workshop W-14. A syntactically valid rule with no
behavioral effect demonstrates that syntax verification (`nginx -t`) and behavioral effect are
2 separate things. See workshop W-14 for the full discussion of the 3 protection layers.

## See also

- Workshop W-14 (Brute force protection) — steps 2 and 3
- Rule Lab (`/rule-lab`) — custom_fragment, snapshot, rollback
- `docker exec waf-waf cat /opt/owasp-crs/rules/z-93-custom.conf` to verify the rules file
