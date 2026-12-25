#!/bin/sh
set -eu
# The images must be built and loaded locally before running this check.
# Use a host-visible directory for bind-mounted ephemeral certificates.
root=$(mktemp -d "${LOT06_TEST_DIRECTORY:-$PWD}/.lot06-check.XXXXXX")
label=lot06-check-$$
net=$label-net
volume=$label-observations
server=$label-collector
docker_host() {
    if [ "${LOT06_DOCKER_VIA_FLATPAK:-0}" = 1 ]; then
        flatpak-spawn --host docker "$@"
    else
        docker "$@"
    fi
}
cleanup() {
    docker_host rm -f "$server" >/dev/null 2>&1 || :
    docker_host network rm "$net" >/dev/null 2>&1 || :
    docker_host volume rm "$volume" >/dev/null 2>&1 || :
    rm -rf -- "$root"
}
trap cleanup EXIT HUP INT TERM
mkdir -p "$root/credentials/server" "$root/credentials/target" "$root/credentials/waf"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=LOT06-local-test -keyout "$root/credentials/ca.key" -out "$root/credentials/ca.crt" 2>/dev/null
issue() {
    identity=$1
    role=$2
    cert_dir=$root/credentials/$role
    openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$identity" -keyout "$cert_dir/key.pem" -out "$cert_dir/request.pem" 2>/dev/null
    if [ "$role" = server ]; then
        printf '%s\n' 'subjectAltName=DNS:collecteur' 'extendedKeyUsage=serverAuth' > "$cert_dir/ext"
    else
        printf '%s\n' 'extendedKeyUsage=clientAuth' > "$cert_dir/ext"
    fi
    openssl x509 -req -in "$cert_dir/request.pem" -CA "$root/credentials/ca.crt" -CAkey "$root/credentials/ca.key" -CAcreateserial -days 1 -out "$cert_dir/cert.pem" -extfile "$cert_dir/ext" 2>/dev/null
    cp "$root/credentials/ca.crt" "$cert_dir/ca.crt"
    chmod 644 "$cert_dir/key.pem"
}
issue collecteur server
issue target-client target
issue waf-client waf
docker_host network create --internal "$net" >/dev/null
docker_host volume create "$volume" >/dev/null
docker_host run --pull never -d --name "$server" --network "$net" --network-alias collecteur --cap-drop ALL --security-opt no-new-privileges --mount "type=volume,source=$volume,target=/data/observations" --mount "type=bind,source=$root/credentials/server,target=/tls,readonly" -e WAF_COLLECTOR_TLS_CERT=/tls/cert.pem -e WAF_COLLECTOR_TLS_KEY=/tls/key.pem -e WAF_COLLECTOR_CA=/tls/ca.crt waf-playground-lot06-check:collector >/dev/null
tries=0
until docker_host exec "$server" python -c 'import socket; socket.create_connection(("127.0.0.1",8003), 1).close()' 2>/dev/null; do
    tries=$((tries+1))
    if [ "$tries" -ge 10 ]; then docker_host logs "$server"; exit 1; fi
    sleep 1
done
docker_host run --pull never --rm --network "$net" --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,source=$root/credentials/target,target=/tls,readonly" --entrypoint python waf-playground-lot06-check:target -c 'import asyncio; from target.transmission import ObservationTransmitter; sender = ObservationTransmitter.for_collector("https://collecteur:8003", ca="/tls/ca.crt", cert="/tls/cert.pem", key="/tls/key.pem", max_retries=1, retry_delay=0); body = {"observation_id":"test-target", "correlation_id":"test-execution", "created_at":"2026-12-17T12:00:00Z", "status":204}; assert asyncio.run(sender.send_async(body)); assert asyncio.run(sender.send_async(body)); print("target mTLS and retry: PASS")'
docker_host run --pull never --rm --network "$net" --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,source=$root/credentials/waf,target=/tls,readonly" --entrypoint python waf-playground-lot06-check:collector -c 'import json,ssl,urllib.request; c=ssl.create_default_context(cafile="/tls/ca.crt"); c.load_cert_chain("/tls/cert.pem","/tls/key.pem"); body={"observation_id":"test-waf", "event_id":"test-waf", "correlation_id":"test-execution", "timestamp":"2026-12-17T12:00:01Z", "source":"waf", "event_type":"observed", "native_data":{}}; req=urllib.request.Request("https://collecteur:8003/observations",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"}); assert urllib.request.urlopen(req,context=c).status==201; assert urllib.request.urlopen(req,context=c).status==200; print("WAF identity and replay with benign fixture: PASS")'
docker_host exec "$server" python -c 'import os,pathlib,stat; p=pathlib.Path("/data/observations"); print("Collector UID", os.getuid(), "directory", oct(stat.S_IMODE(p.stat().st_mode))); print("Envelopes", [(f.stat().st_uid, oct(stat.S_IMODE(f.stat().st_mode))) for f in p.glob("[!.]*.json")])'
docker_host run --pull never --rm --network none --cap-drop ALL --security-opt no-new-privileges --mount "type=volume,source=$volume,target=/data/observations,readonly" -e WAF_OBSERVABILITY_COLLECTOR_ROOT=/data/observations --entrypoint python waf-playground-lot06-check:backend -c '
from fastapi.testclient import TestClient
from backend.main import app
try:
    with TestClient(app):
        raise AssertionError("backend unexpectedly started")
except RuntimeError as err:
    assert str(err) == "Volume de collecte inaccessible", str(err)
    assert isinstance(err.__cause__, PermissionError), str(err.__cause__)
    print("Backend without the volume group cannot read the volume: PASS")'
docker_host run --pull never --rm --network none --group-add 1003 --cap-drop ALL --security-opt no-new-privileges --mount "type=volume,source=$volume,target=/fixture,readonly" --entrypoint python waf-playground-lot06-check:backend -c '
from errno import EROFS
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from backend.infrastructure.db.models import Base, CollectorCursor, Observation, RawWafEvent, Run, TestExecution
from backend.infrastructure.repositories.collector_poll import poll_collector
from waf_sdk.adapters.modsecurity import ModSecurityAdapter
from pathlib import Path
volume = Path("/fixture")
try:
    (volume / ".dedup_index.json").read_bytes()
except PermissionError:
    pass
else:
    raise AssertionError("the backend can read the private index")
try:
    (volume / "forbidden").write_bytes(b"")
except OSError as err:
    assert err.errno == EROFS, err
else:
    raise AssertionError("the backend can write to the volume")
engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
sessions = sessionmaker(engine)
with sessions.begin() as s:
    s.add(Run(id="test-run", campaign_id="fixture", status="COMPLETED", adapter_type="modsecurity"))
    s.add(TestExecution(run_id="test-run", correlation_id="test-execution", sequence_number=1, started_at="2026-12-17T12:00:00Z"))
args = dict(run_id="test-run", adapter=ModSecurityAdapter("", "", collector_directory=volume), source_name="shared-audit", shared_source=True)
assert poll_collector(sessions, **args) == 2
assert poll_collector(sessions, **args) == 0
with sessions() as s:
    assert s.scalar(select(Observation)).http_status == 204
    assert s.scalar(select(RawWafEvent)).event_type == "observed"
    assert not s.scalar(select(CollectorCursor)).finalized
print("Backend persistence and replay from the read-only volume, private index and denied writes: PASS")'
