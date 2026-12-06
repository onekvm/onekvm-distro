#!/bin/sh

set -eu

usage='usage: tools/extension-ci/control.sh headscale|netbird bind-ipv4 port command [args...]'
[ "$#" -ge 4 ] || { echo "$usage" >&2; exit 2; }
provider=$1
address=$2
port=$3
shift 3
case "$provider" in
    headscale|netbird) ;;
    *) echo "$usage" >&2; exit 2 ;;
esac
python3 - "$address" "$port" <<'PY'
from ipaddress import IPv4Address
import sys

address, port = sys.argv[1:]
if IPv4Address(address).is_unspecified or not port.isdecimal() or not 1024 <= int(port) <= 65535:
    sys.exit("Specify an interface IPv4 address and a port between 1024 and 65535")
PY

engine=${ONEKVM_CONTAINER_ENGINE:-}
if [ -z "$engine" ]; then
    if docker info >/dev/null 2>&1; then engine=docker; else engine=podman; fi
fi
case "$engine" in
    docker|podman) ;;
    *) echo "Expected docker or podman" >&2; exit 2 ;;
esac

umask 077
fixture=$(mktemp -d)
cleanup() {
    if [ -s "$fixture/container" ]; then
        "$engine" rm -f -v "$(cat "$fixture/container")" >/dev/null || true
    fi
    rm -rf "$fixture"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

wait_for_http() {
    for _attempt in $(seq 1 45); do
        if curl -fsS --connect-timeout 1 --max-time 2 "$@" >/dev/null 2>&1; then
            return
        fi
        sleep 1
    done
    echo "$provider did not become ready" >&2
    "$engine" logs --tail 30 "$(cat "$fixture/container")" >&2 || true
    exit 1
}

export ONEKVM_CI_CA_FILE=
export ONEKVM_CI_GUEST_KEY_FILE="$fixture/guest.key"
export ONEKVM_CI_PEER_KEY_FILE="$fixture/peer.key"

if [ "$provider" = headscale ]; then
    export ONEKVM_CI_CONTROL_URL="https://$address:$port"
    export ONEKVM_CI_CA_FILE="$fixture/config/tls.crt"
    mkdir "$fixture/config"
    openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=onekvm-ci-headscale \
        -addext "subjectAltName=IP:$address" -keyout "$fixture/config/tls.key" \
        -out "$ONEKVM_CI_CA_FILE" >/dev/null 2>&1
    cat >"$fixture/config/config.yaml" <<EOF
server_url: "$ONEKVM_CI_CONTROL_URL"
listen_addr: "0.0.0.0:8080"
grpc_listen_addr: "127.0.0.1:50443"
noise:
  private_key_path: /var/lib/headscale/noise.key
prefixes:
  v4: 100.64.0.0/10
  v6: fd7a:115c:a1e0::/48
database:
  type: sqlite
  sqlite:
    path: /var/lib/headscale/db.sqlite
dns:
  magic_dns: false
  override_local_dns: false
derp:
  urls: []
  auto_update_enabled: false
  server:
    enabled: true
    region_id: 900
    region_code: ci
    region_name: OneKVM CI
    stun_listen_addr: "0.0.0.0:$port"
    private_key_path: /var/lib/headscale/derp.key
    automatically_add_embedded_derp_region: true
disable_check_updates: true
tls_cert_path: /etc/headscale/tls.crt
tls_key_path: /etc/headscale/tls.key
EOF
    "$engine" run -d --cidfile "$fixture/container" \
        -p "$address:$port:8080" -p "$address:$port:$port/udp" \
        -v "$fixture/config:/etc/headscale:ro" \
        docker.io/headscale/headscale@sha256:4f36e125a41713eedc98a7baa5ab6849fd8c4f769281d832997eb2e59d7ace37 serve >/dev/null
    wait_for_http --cacert "$ONEKVM_CI_CA_FILE" "$ONEKVM_CI_CONTROL_URL/health"
    container=$(cat "$fixture/container")
    user_id=$("$engine" exec "$container" /ko-app/headscale users create onekvm-ci -o json | jq -er '.id')
    for key_file in "$ONEKVM_CI_GUEST_KEY_FILE" "$ONEKVM_CI_PEER_KEY_FILE"; do
        "$engine" exec "$container" /ko-app/headscale preauthkeys create \
            --user "$user_id" --expiration 30m -o json | jq -er '.key // .Key' >"$key_file"
    done
else
    export ONEKVM_CI_CONTROL_URL="http://$address:$port"
    cat >"$fixture/config.yaml" <<EOF
server:
  listenAddress: ":8080"
  exposedAddress: "$ONEKVM_CI_CONTROL_URL"
  healthcheckAddress: ":9000"
  stunPorts: [$port]
  authSecret: "$(openssl rand -hex 32)"
  dataDir: /var/lib/netbird
  disableAnonymousMetrics: true
  disableGeoliteUpdate: true
  auth:
    issuer: "$ONEKVM_CI_CONTROL_URL/oauth2"
  store:
    engine: sqlite
    encryptionKey: "$(openssl rand -base64 32)"
EOF
    "$engine" run -d --cidfile "$fixture/container" \
        -p "$address:$port:8080" -p "$address:$port:$port/udp" \
        -e NB_SETUP_PAT_ENABLED=true \
        -v "$fixture/config.yaml:/etc/netbird/config.yaml:ro" \
        -v /var/lib/netbird \
        docker.io/netbirdio/netbird-server@sha256:b962331905fcef260ff6d1e55c0bc8a7eb3739bc368873e8c8544878d5b92f56 >/dev/null
    wait_for_http "$ONEKVM_CI_CONTROL_URL/api/instance"
    jq -nc --arg password "$(openssl rand -hex 24)A9z" \
        '{name:"OneKVM CI",email:"ci@onekvm.test",password:$password,create_pat:true,pat_expire_in:1}' |
        curl -fsS --max-time 30 -H 'Content-Type: application/json' \
            --data-binary @- "$ONEKVM_CI_CONTROL_URL/api/setup" >"$fixture/admin.json"
    jq -er '"Authorization: Token " + (.personal_access_token | strings)' \
        "$fixture/admin.json" >"$fixture/auth-header"
    for peer in guest peer; do
        printf '{"name":"%s","type":"one-off","expires_in":1800,"auto_groups":[]}\n' "$peer" |
            curl -fsS --max-time 15 -H "@$fixture/auth-header" -H 'Content-Type: application/json' \
                --data-binary @- "$ONEKVM_CI_CONTROL_URL/api/setup-keys" >"$fixture/key.json"
        jq -er '.key | strings' "$fixture/key.json" >"$fixture/$peer.key"
    done
    rm -f "$fixture/admin.json" "$fixture/auth-header" "$fixture/key.json"
fi

[ -s "$ONEKVM_CI_GUEST_KEY_FILE" ] && [ -s "$ONEKVM_CI_PEER_KEY_FILE" ] || exit 1
"$@"
