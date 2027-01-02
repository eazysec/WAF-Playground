---
id: FAQ-WAF-INSPECT-001
title: "WAF blocks my requests to /lab/encoding/ or /lab/benign/ before they reach the target"
lang: en
audience: learner
domain: WAF
topics:
  - WAF prevention mode
  - HTTP Playground
  - workshops
  - encoding analysis
status: DRAFT
summary: >
  In prevention mode (blocking), the WAF inspects and blocks requests containing malicious
  patterns — even if those requests are meant to observe lab behavior. Two solutions:
  switch to detection mode for analysis, or use HTTP Playground knowing some requests
  will be blocked.
---

# WAF blocks my requests to /lab/encoding/ or /lab/benign/ before they reach the target

## Symptom

You are following workshop W-13 (WAF evasion) and your curl commands return HTTP 403 instead
of the expected JSON response from `/lab/encoding/`. Example:

```bash
curl -sk "https://$VM_IP/lab/encoding/?input=%2e%2e%2fetc%2fpasswd"
# Returns: 403 Forbidden — instead of {"input_received": "..."}
```

The same issue can occur with `/lab/benign/` when the input contains SQL keywords or XSS
patterns (workshops W-05b, W-06).

## Cause

The WAF is in prevention mode (`rule_engine=blocking`). It inspects all request parameters
before forwarding the request to the target. If a parameter contains a recognized malicious
pattern — such as `%2e%2e%2f` (encoded path traversal) or `OR 1=1` (SQL injection) — the WAF
blocks the request with HTTP 403 or 429.

The request never reaches `/lab/encoding/` or `/lab/benign/`. The target returns no JSON
response.

This behavior is **correct**: it is exactly what the WAF is designed to do. But to analyze
what the target receives as input, the request must reach the target.

## Solution — Switch to detection mode for analysis

Temporarily switch to detection mode before running analysis requests:

```bash
export VM_IP=192.168.56.101

# Switch to detection mode
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "detection"}}'

# Verify
curl -sk https://$VM_IP/api/waf/config | python3 -c \
  "import sys,json; print('rule_engine:', json.load(sys.stdin).get('rule_engine'))"
# Expected: detection

# Run your analysis requests
curl -sk "https://$VM_IP/lab/encoding/?input=%2e%2e%2fetc%2fpasswd" | python3 -m json.tool

# Switch back to prevention mode after analysis
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking"}}'
```

In detection mode, the WAF logs alerts but allows requests through. The target receives the
input and returns its JSON response.

## Pedagogical note

The fact that the WAF blocks these requests in prevention mode IS the expected observation:
it demonstrates that the WAF inspects and blocks malicious patterns, even in an analysis context.

To observe the **application result** (what the target receives), lift the WAF block. To observe
**WAF behavior** (blocked or not), stay in prevention mode and note the HTTP 403 responses.

## See also

- Workshop W-13 (WAF Evasion Techniques) — step 1b
- Workshop W-05b (WAF signature vs real attack) — steps 1 and 3
- `GET /api/waf/config` to check the active mode
