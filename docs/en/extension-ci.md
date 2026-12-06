# Network extension upgrade acceptance

English | [简体中文](../zh/extension-ci.md)

Each test case uses an isolated control plane, one disposable OneKVM guest, and
one reference peer. Tailscale uses Headscale; NetBird uses a self-hosted NetBird
stack. Package upgrades are tested using baseline and candidate `.ipks` bundles
built for the same machine and kernel ABI, containing the required client and
runtime dependencies. At least one of the candidate extension or client packages
must advance in version under `opkg` rules.

| Step | Pass criteria |
| --- | --- |
| Install baseline bundle | Extension manager installs cleanly, joins the network with a one-time key, and reports online |
| Check traffic | Ping the reference peer's tunnel IP from the guest's assigned tunnel IP |
| Install candidate bundle | Extension or client package version advances, extension remains enabled, and original tunnel IP and traffic recover without re-enrollment |
| Reboot guest | Boot ID changes, and extension status, original tunnel IP, and traffic pass again |

## Starting a temporary control plane

`tools/extension-ci/control.sh` requires Docker or Podman, Python 3, `jq`, `curl`,
and OpenSSL. Pass an IPv4 address and port on the runner reachable by both the
guest and the reference peer. Headscale starts local DERP and STUN servers;
NetBird starts its built-in IdP, management, signal, and relay services.
Containers and databases are removed when the test command exits.

```sh
tools/extension-ci/control.sh headscale "$RUNNER_TEST_IP" 18851 ./run-tailscale-case
tools/extension-ci/control.sh netbird "$RUNNER_TEST_IP" 18852 ./run-netbird-case
```

The case command reads the control-plane URL from `ONEKVM_CI_CONTROL_URL` and the
reference peer's one-time key from `ONEKVM_CI_PEER_KEY_FILE`. For Headscale cases,
add `ONEKVM_CI_CA_FILE` to the trust store on both the test guest and reference
peer. After the reference peer joins, pass its tunnel IPv4 address to the upgrade
script. The NetBird control plane uses HTTP within the isolated test network. Each
case uses its own keys, database, and snapshot; archived logs need only versions,
stage results, and traffic checks.

## Verifying upgrades

The case command prepares a clean OneKVM guest with SSH enabled using a configured
public key and host-key verification, then invokes the upgrade script. The script
installs, configures, and enrolls through the extension manager, and uses the same
guest to install the candidate bundle and reboot. The reference peer stays online
throughout the case and replies to ICMP over the tunnel.

```sh
tools/extension-ci/upgrade.sh "$EXTENSION" "$GUEST_SSH_TARGET" \
    "$PEER_OVERLAY_IP" "$BASELINE_IPKS" "$CANDIDATE_IPKS"
```

Pass the guest enrollment key via `ONEKVM_CI_GUEST_KEY_FILE`. After baseline
connectivity passes, the key is removed from the guest so the client must
reconnect using only persisted state. Exit status and stdout can be used for CI
verdicts and archiving. Post-RAUC system upgrade re-enrollment can reuse the same
control plane and reference peer, verifying extension recovery and tunnel traffic
after slot switch.
