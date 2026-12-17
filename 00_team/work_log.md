# Work log

2026-12-03: Reviewed the 14-page assignment and created the independent delivery scaffold. No application or infrastructure deployed.
2026-12-03: Recorded student name: naser rahmati; final submission name: rahmati_final_project.
2026-12-03: Selected kubeadm and two budget Eco-Small4 VMs in Bamdad. Added authenticated, read-only Ansible catalog discovery with pagination. Live verification and provisioning remain pending.
2026-12-03: User passed Ansible syntax check; first live run failed TLS before authentication. Corrected API region to ir-central1, deferred unavailable v3 SSH-key discovery and pinned local module interpreter to Ansible Python. Version 0.2.1.
2026-12-03: Authenticated discovery reached /servers; schema check failed. Added safe type diagnostics and first-page null-to-empty normalization with regression checks; actual response type remains to be confirmed. Version 0.2.2.
2026-12-03: Confirmed servers response is a JSON mapping without a data key, not data:null. Kept schema rejection; added top-level field names and HTTP metadata to safe diagnostics. Actual response envelope remains unknown. Version 0.2.3.
2026-12-03: Confirmed v3 /servers returns {} for authenticated user. Added targeted read-only v3/v1 structural comparison instead of treating unknown envelope as empty inventory. Version 0.2.4.
2026-12-03: User confirmed valid data:[] from authenticated v1 Bamdad server list; v3 returned {}. Switched only server discovery to documented unpaginated v1 AZ-scoped route; other catalogs remain v3. Version 0.2.5.
2026-12-05: User-provided successful discovery: 6 AZs, 192 flavors, 72 images, 47 networks, 6 firewalls and 0 Bamdad servers. Selected eco-2-2-0 and Ubuntu 24.04 image bffe688a-190b-41de-b038-dd9fe4f3270c. Network, firewall and SSH provisioning remain pending; no paid resources created.
2026-12-05: Version 0.3.0: implemented project-specific Ansible module and plan/apply wrapper for dedicated DHCP private network, role-specific firewalls and two budget Ubuntu VMs. Registered SSH fingerprint and four authorized admin /32s. Added daily compute cap, reviewed-plan hash, single-controller lock and pending POST journal. 25 local regression tests passed; live plan/apply and SSH verification pending. Copy back to D: was not executed because the automatic approval service returned 404; transfer package prepared in the permitted E: workspace.
2026-12-05: Version 0.3.1: user live plan succeeded; first network POST returned HTTP 400 and stopped before firewall/VM steps. Failure body was not retained. Added bounded sanitized validation logs and explicit recovery for the confirmed rejected initial network request; fresh remote absence checks, archived journal and exactly one network POST. 28 local tests passed; root cause and successful creation still pending.
2026-12-06: Version 0.3.2: live API identified NET_ALLOCATION_POOL_REQUIRED. Added DHCP pool 10.20.30.10 through 10.20.30.250, serialized as start,end based on official provider source; added config controls, backend bounds checks and readback verification. Recovery is restricted to that recorded rejection and sends one corrected network request, preserving the old journal. 30 local tests passed; live acceptance pending.
2026-12-06: Version 0.3.3: user readback confirmed successful network creation, matching receipt subnet ID and intended CIDR/DHCP/pool/gateway. Fixed ownership validation for provider subnet-level marker with matching parent ID/name; network-level markers remain supported. Simulated provider updated to match live response; 33 tests passed. Next step: read-only plan reusing the existing network; firewalls/VMs pending.
2026-12-06: Version 0.3.4: user current catalog confirms selected Ubuntu ID ACTIVE with version 24.04; prior generic image failure cause remains unconfirmed. Split image presence/status/version checks into specific diagnostics and normalize equivalent numeric version/status case. No image replacement or API mutation. 37 local tests passed; read-only plan rerun pending.
2026-12-06: Version 0.3.5: user confirmed router:external=null and shared=false on the verified project network. Fixed nullable metadata validation after all ownership/subnet checks, explicitly requiring unshared=false metadata and rejecting positive external flags/unknown types. No cloud mutation needed. 41 local tests passed; main read-only plan pending.
2026-12-06: Version 0.3.6: Master firewall exists with matching response_received ID. Provider default IPV4/IPV6 EGRESS rules have blank protocol/srcDest and zero ports; blank address caused ValueError. Added family-aware normalization and exact existing IPv6 outbound baseline acceptance; unexpected ingress remains rejected. Fake provider now matches live default encoding. 45 local tests passed. Next step: read-only plan reusing network and Master firewall; no VM creation reached.
2026-12-06: Version 0.3.7: live ANY-rule POST rejected HTTP422 because portMin/portMax require explicit zero values. Added zeros to ANY request serialization, request-format review-hash marker and pending-rule guard against digest-change bypass. Added read-only-cloud/local-archive recovery for the exact recorded old-rule422. 49 tests passed. Next: recover_rule then read-only plan; no VM creation reached.
2026-12-06: Version 0.3.8: confirmed private ANY ingress rule exists with matching receipt ID; provider readback encodes ANY as string0. Added canonical provider0/ANY and standard6/TCP17/UDP normalization without request/allowlist changes. Mock provider now returns numeric strings. 52 local tests passed, including existing pending-rule reconciliation without duplicate POST. Next: read-only plan; no recovery replay, no VM creation reached.
2026-12-06: Version 0.3.9: user completed both firewalls; first VM POST rejected name/sshKeyName with VALIDATION_ALPHA_NUM. Updated VM names to rahmatik8smaster01/rahmatik8sworker01 and SSH alias to devopsfinalproject, retaining original fingerprint/key material. Added exact GET-only/local-archive server rejection recovery and guards against old/new-name duplicates. 58 tests passed; student must register same public key under new alias before recovery and re-plan. No successful VM creation reported.
2026-12-06: Version 0.3.10: alphanumeric VM request rejected HTTP422 fieldtags The tag name is invalid. Removed optional inline tags, added server request-format hash marker and exact GET-only/local-archive recovery for the rejected tagged Master payload. Preserved historical tagged payload identity for old-name recovery. 62 local tests passed. Next: recover_server_tags then read-only plan; successful live VM creation still pending.
2026-12-06: Version 0.3.11: live server request rejected404 FW_NOTFOUND; user v1 securities confirms both firewall IDs and same real/displaynames. Official provider uses security-group IDs in Name field. Changed VM firewallNames to verified IDs, cross-correlated through v1 AZ list; retained firewall enforcement and added attachment-ID readback validation. Added exact GET-only/local-archive FW404 recovery and new review-format marker. 67 tests passed; live v3 acceptance and VM creation pending.
2026-12-06: Version 0.3.12: user confirmed Master58fea778-f482-411a-95c7-3235c95185db ACTIVE; public95.38.186.205 private10.20.30.100. API repeats same expected firewall twice in both list/detail. Changed readback from exact rowcount to per-entry expected-identity validation. Updated inventory. 71 tests passed, including reuse of pending existing Master and creating only Worker. Next: read-only plan, no recovery replay; SSH/Kubernetes pending.
2026-12-06: Version 0.3.13: both VMs/API and public root SSH/routes verified. Private ping and TCP22 timeout in both directions; Worker sshd listens globally, UFW inactive. Removed unproven protocol0=ANY assumption; prepared explicit TCP+UDP ports1-65535 from private/24 on both dedicated firewalls. Exact legacyprivate0 tolerated without transport credit; no VM/network changes. 74 local tests passed. Live apply and private TCP/UDP verification pending; kubeadm not installed.
2026-12-07: Version 0.3.14: first Master privateTCPrangePOST had unknown transport/JSON outcome; fresh rule list lacks the rule and journal has request_started/noID. Added safe transport stage/status/type metadata and explicit one-attempt same-policy privateTCP replay with fresh absence check and original UNKNOWN evidence archive. A delayed original may still yield identical duplicate rules; no automated repeat or VM/network operations. 79 tests passed. Live replay and connectivity pending.
2026-12-07: Version0.3.15: Master privateTCP request accepted with matching receipt but wire range0-0. User verified Worker-to-Master TCP22 exit0 and privateHTTP6443 HTTP200. Added transport full-range wire normalization (not protocol0=ANY), mock collapse behavior and pending receipt reconciliation. 82 tests passed. Expected remaining3rules only; reverse TCP and UDP tests pending; stop temporaryHTTP listener before kubeadm.
2026-12-08: Version0.4.0: user confirmed both private UDP8472 directions, alongside TCP22 both ways and Worker-to-Master6443. Added actual SSH inventory, read-only node preflight and two fresh-node roles for base prerequisites/containerd systemd+CRI, with unsupported/runtime/cluster guards. 90 local tests passed and YAML/Jinja parsed. Live host preflight/setup/idempotence pending; no Kubernetes installed.
# 2026-12-10 - v0.5.0 package and offline-image stage

- Student confirmed both node-preparation plays finish with changed=0,
  failed=0 and unreachable=0; containerd 2.2.1 with healthy CRI/systemd cgroups.
- Worker apt-daily update had held the APT list lock for over three hours;
  student stopped the service/timer for retry. Timer restoration is documented.
- Official pkgs.k8s.io and registry.k8s.io returned HTTP 403 from the VMs,
  controller and Windows. OpenSUSE Kubernetes backend key returned HTTP 200
  from controller. No proxy/VPN is available.
- Student successfully pulled pause:3.10 via DaoCloud by the digest independently
  checked against the official Kubernetes promotion map.
- Added pinned package installation, signed APT source/key, held versions,
  exact kubeadm image requirements, official-promotion digest lock, controller
  collection with archive checksums and Ansible offline containerd import.
- Local validation: 97 unit tests passed; 16 YAML files, Jinja expressions and
  Python syntax parsed. No actual Ansible installation/import executed locally.
- Kubernetes installation, image collection/import, init/join and CNI remain
  pending live verification. No cloud resources or firewall rules changed.

# 2026-12-10 - v0.5.1 APT source repair

- Student restored SSH-agent identity and the install reached both nodes.
- Live 0.5.0 install changed two files per node, then package-facts failed because
  APT rejected the project's generated source line as malformed. No Kubernetes
  package installation task was reached.
- Replaced inline newline-escape rendering with a shared APT source template
  and literal blocks for kubelet options/image receipts. Added an identity- and
  source-checked repair playbook because installer preflight also invokes APT.
- Regression checks validate exact flat-repository source fields, physical
  line ending and private node-IP options. Live repair/install remains pending.

# 2026-12-13 - v0.5.2 archive completeness correction

- Both node package installs succeeded, required image lists matched and holds
  were applied. All seven mirror pulls finished on the controller.
- Six images imported successfully on both nodes. etcd import failed because
  its tar lacked the amd64 config and multiple Docker-manifest layer members.
- Corrected archive acceptance: SHA256 alone checks transport integrity, not
  whether all image dependencies were exported. Cached and new exports now
  require their canonical tag, Linux amd64 config and all manifest layers.
- Added explicit export platform, pre-import full bundle validation, local
  platform-specific containerd import, and exact complete-status checks.
- No changes to cloud resources, packages, keys, or cluster bootstrap. Live
  rebuild of the etcd tar and subsequent import are still pending verification.

# 2026-12-13 - v0.5.3 direct etcd OCI rebuild

- 109 local tests passed. A real Windows download of all 17 etcd layers produced
  a validated 22,384,640-byte OCI archive. Remote AlmaLinux/import is not verified yet.

- 0.5.2 correctly rejected the incomplete etcd tar; Docker then refused its
  explicit Linux amd64 export. The six other cached archives remained valid.
- Added direct registry reconstruction for etcd using an index snapshot whose
  bytes match the existing official promotion digest. Its amd64 child manifest,
  config and all layers are size/hash verified before building an OCI tar.
- Keeps anonymous registry tokens in memory, drops them on cross-host redirects,
  preserves verified blobs for retries, and leaves old archives intact on failure.
- Local unit coverage includes index tampering, platform ambiguity, complete OCI
  construction, blob corruption/cache reuse and credential-safe redirects.
- No changes to VM resources or cluster bootstrap. Live etcd rebuilding/import
  remains pending; do not mark the cluster ready.

# 2026-12-13 - v0.6.0 private-address cluster bootstrap

- Student completed seven image imports on both nodes, then repeated preload
  with changed=0, failed=0, unreachable=0, skipped=7 for each.
- Prepared pinned Flannel v0.28.11/CNI-plugin v1.10.0-flannel1 assets, authenticated
  platform-index proofs from official GHCR, and a direct verified asset collector.
- Added fixed kubeadm init/join templates, node ownership/drift checks, sandbox
  image alignment, private node addresses, short-lived hidden join credentials,
  and CNI/CoreDNS/node-readiness checks. No cloud infrastructure changes.
- Cluster initialization, joining and CNI rollout are not yet verified live.

# 2026-12-13 - v0.6.1 controller address update

- Bootstrap stopped during initial SSH fact gathering with no node changes.
- After ssh-agent reload, Master returned pong and Worker still timed out.
  Student reported controller HTTP egress 147.135.40.97 and authorized adding it
  while retaining the four prior permitted addresses.
- Appended the new /32; adjusted exact-four validation to a bounded list of
  unique public IPv4 hosts. Added regression coverage for a three-rule-only update
  on existing VMs and idempotent reapplication. Actual cloud apply remains pending.
- Student may use an existing permitted connection temporarily. Existing SSH
  keys, VM inventory, private transport rules and bootstrap settings are unchanged.

# 2026-12-13 - v0.6.2 existing-only admin rule updates

- Full provisioning plan stopped before changes because the original flavor
  offer's resources/availability no longer passed catalog validation.
- Added explicit plan-access/apply-access modes, verifying existing resource
  ownership/bindings while avoiding new-offer catalogs and forbidding all resource
  creation/deletion. Only exact desired admin ingress POSTs are permitted.
- Exact rule additions and resource IDs are bound into the access review hash;
  unknown journals still block replay. Actual cloud access update remains pending.

# 2026-12-13 - v0.6.3 private Worker management route

- Student applied the three new-address admin rules successfully; API verified
  existing resource IDs and addresses. Public Worker SSH still timed out.
- Master SSH source was observed as 77.237.76.83, not the HTTP egress IP. Master
  connected to private Worker TCP22 immediately.
- Prepared local-key, strict-host-checking SSH forwarding through Master to the
  private Worker. Public identity is retained separately from its SSH endpoint.
- Nested SSH authentication, bootstrap and public-path diagnosis remain pending.

# 2026-12-13 - v0.6.4 SSH session runner

- The 0.6.3 live ping again failed Master authentication, with the proxied Worker
  closing its connection. Nested Worker authentication has not been established.
- Added a dedicated per-run SSH agent, explicit local key unlock and fingerprint
  check, shared environment for connectivity/bootstrap and own-agent cleanup.
- The bootstrap mode gates init/join on syntax-check and both-host ping success.
  Caller agent state, private keys, cloud access policy and VM settings are not
  changed by the runner. Live runner/bootstrap verification remains pending.


## 2026-12-17 ? 0.7.0 network smoke stage

Student bootstrap succeeded on both nodes. Subsequent kubectl output shows both
v1.37.4 nodes Ready on their intended private IPs and all listed system/CNI pods
Running with zero restarts. Added an officially digest-locked BusyBox collector
and temporary two-node HTTP/DNS/ClusterIP/32KiB payload probes, with ownership
checks, explicit cleanup after success and local evidence export. The SSH runner
now supports smoke using one temporary key agent. Live smoke results pending.

## 2026-12-17 ? 0.7.1 smoke test without a new download

Student BusyBox collection hit a mirror TLS handshake timeout before producing an
archive/manifest; no smoke pods were created. Student inspected the existing
Flannel image and confirmed nc/nslookup/sh/timeout/wc/wget, with no httpd.
Changed smoke staging to verify/reuse the already collected CNI archive and
existing Flannel image. Added a fixed-path HTTP responder behind nc, retaining
all cross-node DNS/Service/HTTP/payload checks and scoped cleanup. Local response
checks passed; live cluster smoke remains pending.

## 2026-12-17 - 0.7.2 empty kubectl discovery fix

Student smoke execution passed node staging and reached reserved-resource discovery.
The successful kubectl query returned empty stdout with no pre-existing resources;
from_json failed before creating probe pods. Normalize only empty/whitespace
stdout from that query to an empty items list, then preserve ownership checks
and skip old-pod deletion for the empty list. Nonempty malformed JSON or invalid
schema remains an error. No namespace cleanup or image download is needed.

## 2026-12-17 - 0.7.3 successful live smoke and fact compatibility

Student's 0.7.2 smoke run passed overlay HTTP, DNS, Service routing and 32KiB
payloads both ways, removed its owned test objects and saved local evidence.
Master ok=41 changed=5 and Worker ok=16 changed=0; both failed=0/unreachable=0.
Replaced the deprecated injected timestamp fact with explicit source-host facts
for delegated evidence writing. Student selected GitHub owner nasserrahmati1355;
current connector authenticates a different account, so no GitHub changes were
made. Official Python 3.12-slim index/amd64 descriptor metadata verified for the
next controller download probe; application image and code are still pending.

## 2026-12-17 - 0.8.0 application and offline Docker build stage

Student completely pulled the official Linux amd64 Python 3.12-slim image by
sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217.
Implemented a small FastAPI task API with health/readiness/info, protected CRUD,
bounded ephemeral state and Prometheus request/latency/task metrics. Added
nonroot Docker targets, a checksum-locked offline wheelhouse and controller
verification that builds/tests images and checks a temporary loopback container.
All 22 wheel files match official PyPI release checksums. Thirteen application,
package and real local TCP tests passed; 151 Ansible regressions passed. The
Windows source test runtime was Python 3.13; the target Docker runtime is 3.12.
Actual Linux image build/run, image push, Helm, HTTPS and CI are still pending.
No real credentials were collected or included; local verification generates and
removes its own short-lived write key. No Kubernetes resources were changed.

## 2026-12-17 - 0.9.0 GitHub account and CI preparation

Student 0.8.0 Docker build succeeded, including nine API tests, real HTTP checks,
HEALTHCHECK and cleanup. Prepared the selected-account GitHub CLI login/session,
a real local infrastructure baseline plus application feature-branch script,
and a pinned-checkout CI workflow. PR test jobs are read-only; a separate main
push job needs passing tests before GHCR publication with GITHUB_TOKEN. The
CLI archive SHA256 was verified against official GitHub release metadata.
Actual login, repository visibility/creation, PR, green remote CI and registry
publication are still pending. No GitHub remote write has been executed.
