# Validation status

## Student-run live discovery

The user successfully ran discover.yml 0.2.5 on AlmaLinux with Ansible 2.21.3.
Reported: ok=75, changed=3, failed=0, unreachable=0, skipped=25.
Catalogs: 6 AZs, 192 flavors, 72 images, 47 networks, 6 firewalls and 0 Bamdad servers.
This establishes read access; it does not establish creation access or successful deployment.

Selected entries from the supplied authenticated catalog:
- region ir-central1, AZ ir-thr-ba1, state UP.
- eco-2-2-0: 2 CPU, 2048 MiB, 30 GB, 467280 IRR/day each.
- ACTIVE Ubuntu 24.04 image bffe688a-190b-41de-b038-dd9fe4f3270c.
- Student registered devops-final-project SSH key and supplied its SHA256 fingerprint.

## Local 0.3.0 verification

- Five existing catalog template regression tests.
- Twenty provisioning tests with an in-memory simulated provider, no network.
- YAML and Jinja syntax parsing of playbooks/config/task files.
- Creation payload required fields and enums compared with the official v3 specification.
- Transport uses TLS verification and refuses redirects; POSTs are never automatically retried.
- Transfer archive checked for integrity and exclusion of generated state/credentials.

New live plan and apply have NOT run against the student's account. Live SSH-key
response shape, v1 AZ-scoped network reads, create payload acceptance, DHCP/default
routing, public IP allocation and firewall enforcement remain to be verified.
After resources exist, verify SSH, private communication, IP routes and allowed/denied
network access before kubeadm installation. Kubernetes/application deployment remains pending.


## 0.3.1 live evidence and regression checks

User plan succeeded: expected fingerprint, live quote 934560 IRR/day and no pending
requests. User apply then received HTTP 400 from POST /v3/networks. Only network
submission was reached; failure response body was not retained by 0.3.0.
Root cause remains unknown. Added redacted HTTP validation logging and an explicitly
invoked one-network-only recovery helper for that confirmed rejected request.
28 local tests passed, including credential/resource-data redaction, required original
journal, one-network-only recovery, and preservation of the rejected journal.
No successful cloud creation or enforcement/SSH test has been observed yet.

## 0.3.2

Confirmed user error: HTTP 400 with errors[0].reason NET_ALLOCATION_POOL_REQUIRED.
Added explicit allocation pool to both create paths, with shared validation/builder.
Readback now checks the provider's allocation-pool fields. Recovery checks the known
recorded rejection and preserves the original journal before one corrected request.
30 local tests passed, including pool inclusion, out-of-subnet rejection, pool drift,
and migration of the rejected old payload to the corrected payload without creating
firewalls/VMs. No successful live network creation has been observed yet.

## 0.3.3

Live evidence: network exists; bound subnet owns the marker and all requested
settings match. The POST receipt ID equals that subnet ID, phase response_received.
33 local tests passed. Regression cases cover observed subnet marker placement,
no recreation, rejection of a marker on a differently bound subnet, and continued
support for network-level markers. Firewall/VM API creation remains untested.

## 0.3.4 image validation diagnostics (2026-12-06)

The user reran a read-only catalog query and confirmed the selected ID remains
ACTIVE in Bamdad with osVersion "24.04". Therefore removal of the image is not
established; the cause of the earlier generic error remains unconfirmed.
Image-ID presence, status and OS version are now checked separately. Failures
report public catalog values/types or zone/total counts. Equivalent numeric 24.04
and case/whitespace variants of ACTIVE are normalized; missing, inactive or different
OS versions still fail. No image replacement, selection fallback or write retry occurs.
37 local tests passed. Next step is the same read-only main plan; no new API mutations
have occurred during this diagnostic work.

## 0.3.5 nullable network external metadata (2026-12-06)

User confirmed router:external is null (NoneType), shared is false (bool), and
route:external/isExternal are absent on the created project network. The old
identity check incorrectly rejected null as external. Null is now treated as
unspecified metadata only after all existing ownership, subnet-parent, CIDR, DHCP,
allocation-pool and no-gateway checks pass. shared must explicitly be boolean false.
Every external-flag alias rejects true and unexpected scalar types. No API mutation
or metadata rewrite is needed. Unknown/null shared status remains a failure.
The simulated provider now reflects the exact observed null/shared=false shape.
41 local tests passed, including true external aliases, unknown/shared flags and
unexpected types. Next step remains a read-only plan reusing the existing network.

## 0.3.6 provider firewall default encoding (2026-12-06)

User readback confirms Master firewall 843702d6-7635-4602-910d-c3bec25865fe was
created, with response_received journal for the same ID. The provider creates two
EGRESS rules despite createDefaultRules=false: IPV4 and IPV6, empty protocol and
srcDest, zero ports. The empty address caused the previous generic ValueError.

Rule canonicalization now interprets empty srcDest as the all-addresses CIDR for
the reported family (0.0.0.0/0 or ::/0), empty protocol as ANY, and zero ANY ports
as unrestricted. Invalid addresses and address-family mismatch remain errors.
IPv4 default egress matches the existing desired rule. The exact provider IPv6
ANY EGRESS baseline may remain; it is not created by this code, no IPv6 ingress is
allowed, and public VM IPv6 remains disabled. Unexpected ingress/rules still fail.
No default-rule deletion, new ingress permission or firewall recreation is needed.

The simulated provider now returns the observed default rules, not an empty list.
45 local tests passed, including both empty encodings, IPv4 equivalence and rejection
of IPv6 ingress. Run the read-only plan next, then review the new hash. The remaining
firewall creation journal is reconciled only after validating the existing firewall
in apply. No VM creation has yet been reached in the user's live run.

## 0.3.7 explicit zero ports for ANY rules (2026-12-06)

The live Master private-ingress ANY rule POST was rejected with HTTP 422:
VALIDATION_MIN for portMin and portMax, each reporting required ["0"].
ANY payloads now explicitly include portMin=0 and portMax=0; TCP port-specific
payloads are unchanged. Rule comparison remains canonical, so source/protocol/port
access semantics do not broaden. The plan includes request_format to invalidate
previous review hashes when serialization changes.

Pending-request protection now checks rule journals before cloud mutation so a
changed payload digest cannot bypass an unresolved old rule request. Existing,
verified rules may reconcile their journal; absent unresolved rules stop apply.

For this exact recorded rejection, run:

```bash
python3 recover_rule.py --previous-http-422
bash run-infra.sh plan
```

The helper performs only GETs and a local journal archive, no cloud POST or other
mutation. It requires a verified existing Master firewall, exactly one old pending
private-ingress ANY rule lacking both ports, its exact label/digest, phase
request_started, and matching HTTP 422 validation fields/reasons/required-zero
parameters for that firewall. It preserves the rejected record under
state/rejected-http422. Unrelated errors or uncertain requests are not recovered.
Afterward review the new plan hash; normal apply submits the corrected rule.

49 local tests passed, including payload zeros, no bypass of an old pending digest,
archive-only recovery, corrected submission after re-plan, and rejection of unrelated
422 errors. Live acceptance of the corrected rule is still pending. No VM creation
has been reached in the user-reported run.

## 0.3.8 numeric protocol readback (2026-12-06)

The user confirmed private-ingress rule c9bc11ea-4dd5-44d4-8223-0b1f63217ef9 exists
and its ID equals the response_received journal ID. Its source is 10.20.30.0/24,
ports are zero, and readback protocol is "0" for the submitted ANY protocol.
Canonical comparison now recognizes that observed provider-specific encoding.
This does not assert IANA protocol 0 means ANY; it is provider API equivalence,
and actual private TCP/UDP connectivity still must be tested after the VMs boot.
TCP/UDP readback numbers "6"/"17" are also normalized, retaining port/source checks.
Standard numeric reference: https://www.iana.org/assignments/protocol-numbers/

Only response comparison changes; request bodies, allowed CIDRs and port permissions
are unchanged. The simulated provider now returns numeric protocol strings for
created rules. A verified matching pending rule reconciles without another POST.
52 local tests passed, including confirmed numeric ANY, numeric TCP/UDP and repeated
apply with an existing pending rule and no duplicate POST. Unknown/extra ingress
still fails. Next: run the read-only main plan; do not invoke recovery helpers.
No VM creation has yet been reached in the user-reported live run.

## 0.3.9 alphanumeric server/key API names (2026-12-06)

The user reached POST /v3/servers after completing both role firewalls. The provider
rejected name and sshKeyName with VALIDATION_ALPHA_NUM. No successful VM creation
has been reported. The selected names contained hyphens, so new server names are
rahmatik8smaster01 and rahmatik8sworker01; SSH alias is devopsfinalproject.
The VM resources/image/subnet/admin IPs/fingerprint remain unchanged. Network and
firewall names remain unchanged because those already exist and passed creation.

Register the SAME existing public key ~/.ssh/devops-final-project.pub in Bamdad
under the additional alias devopsfinalproject. Do not generate a new private key,
change its passphrase, upload its private part, or delete the original alias.
The plan verifies that the new alias has the original expected SHA256 fingerprint.

Next run:

```bash
python3 recover_server.py --previous-http-422
bash run-infra.sh plan
```

The helper only reads cloud state and archives a local rejected journal. It verifies
both completed firewalls/network, new SSH alias fingerprint, absence of both old and
new VM names, exactly one original Master pending request with the exact old payload,
and matching HTTP422 VALIDATION_ALPHA_NUM errors for name and sshKeyName. It preserves
a private snapshot of that rejection before GET preflight so another read error cannot
lose the evidence. It archives the old pending journal under rejected-server-names.
No VM or SSH key is created by the helper. Apply rejects an unresolved server journal
rather than silently bypassing it after renaming. A server found under either old name
also blocks the new-name plan; no replacement, deletion or migration is attempted.

58 local tests passed, including local rejection of hyphenated names, new public-key
alias verification, exact archive-only recovery, preservation on unrelated errors,
preflight-failure evidence retention and blocking old/new-name duplicate creation.
The new alias must be registered by the student before recovery/plan. New-name live
VM creation has not yet been attempted. Regenerate/review the plan hash before apply.

## 0.3.10 omit rejected inline server tags (2026-12-06)

The alphanumeric-name VM request reached POST /v3/servers but was rejected with
HTTP 422, field tags, reason "The tag name is invalid." Inline tags are optional
for this assignment and are now omitted from both VM create payloads rather than
guessing another unsupported value. Names, key fingerprint, image, resources,
network and firewall attachments stay unchanged. VM ownership/reuse validation
does not rely on tags. The plan adds server_request_format=no-inline-tags-v1 so
an old reviewed hash cannot authorize the changed serialization.

For the exact recorded rejection:

```bash
python3 recover_server_tags.py --previous-http-422
bash run-infra.sh plan
```

The helper is GET-only against the cloud. It checks the exact error, retains a
private error snapshot, verifies the existing network and completed firewalls,
requires no project VM under old/new names, and matches exactly one pending Master
payload with the previously submitted tags. It archives that local rejected
journal under state/rejected-server-tags. It never deletes evidence or creates a
VM. Unrelated errors, uncertain requests and existing VMs stop recovery. Normal
apply still refuses any unresolved server journal. Historical old-name recovery
continues matching its original tagged payload, not the new tag-free payload.

62 local tests passed, including tag-free payloads, archive-only recovery, retained
records on other errors and pending-request protection. No successful live VM
creation has yet been reported. After recovery review the new plan hash before apply.

## 0.3.11 firewall ID references for VM creation (2026-12-06)

User reported POST /v3/servers HTTP404 FW_NOTFOUND. A fresh v1 /securities read
confirmed both project firewall IDs, display names and real_name values are present,
identical and non-default/non-readonly. Thus a display-name/real-name difference
was not the cause. The official Arvan Terraform provider's resourceAbrakCreate
resolves security-group names and puts securityGroup.ID in ServerSecurityGroupOpts.Name:
https://github.com/arvancloud/terraform-provider-arvan/blob/main/internal/service/iaas/resources/resource_abrak.go

VM payload firewallNames now contains the verified firewall ID, rather than display
name. This follows the official provider's ID-reference convention; v3 acceptance
of this corrected reference is not yet established by a live run. We did not switch
the create endpoint, remove firewall protection, attach Default, or recreate resources.
The plan and apply correlate each v3 firewall ID with the AZ-scoped v1 /securities ID,
name and default/readonly flags before VM creation. VM readback checks the attached
security-group ID when present; exact display-name/ID fallback handles older responses.
The server request-format marker changed, requiring a new reviewed hash.

For the exact recorded rejection:

```bash
python3 recover_server_firewall.py --previous-http-404
bash run-infra.sh plan
```

Recovery only performs cloud GETs and a local journal archive. It requires that
specific FW_NOTFOUND error, matching old tag-free Master payload with display-name
reference, exactly one pending request, verified existing network/firewalls and no
project VM. It preserves the error snapshot and archives the rejected request under
state/rejected-server-firewall. Other 404s/uncertain requests remain blocked.
67 local tests passed, including exact correlated ID serialization, readback ID checks,
GET-only recovery, unrelated404 rejection and missing cross-API ID correlation.
Successful live VM creation is still pending. Existing network/firewall rules are unchanged.

## 0.3.12 repeated security-group entries (2026-12-06)

User confirmed Master 58fea778-f482-411a-95c7-3235c95185db is ACTIVE with no task,
key alias devopsfinalproject, private network attached, public IP 95.38.186.205 and
private IP 10.20.30.100. Both list/detail responses repeat the same expected firewall
ID 843702d6-7635-4602-910d-c3bec25865fe twice. The previous exact-one-row check rejected
this even though both entries identify the same authorized firewall.

Readback now validates every entry instead of requiring exactly one row. Repeated
expected IDs/names are accepted; any additional/wrong ID, unrelated name, empty list
or malformed entry still fails. No cloud resource is changed by this normalization.
The simulated provider now repeats the group entry as observed in live responses.

71 local tests passed, including duplicate readback idempotence, rejecting an extra
ID despite matching names, rejecting malformed/empty groups, and reconciling a pending
existing Master receipt while creating only the missing Worker. No Master replacement
or deletion is needed. Run read-only plan next; the existing receipt may still count
as one pending request and is reconciled during the next verified apply.

Master is running and may incur charges. Guest SSH, private network connectivity,
firewall enforcement, Worker boot and kubeadm remain unverified. Do not rerun any
recovery helper for this already successful Master creation.

## 0.3.13 explicit private TCP/UDP policy; transport verification pending

Both VMs were successfully provisioned and the student verified root SSH through
public IPs. Routes/private addresses are correct. Master has an ARP neighbor for
Worker, but private ping and TCP22 time out in both directions. Worker sshd listens
on 0.0.0.0:22 and UFW is inactive. These observations implicate cloud filtering;
they do not exclude every possible host/network cause.

The earlier assumption that provider readback protocol "0" means effective ANY
transport was not established. It is removed: string/integer zero stays protocol 0
and cannot satisfy desired ANY/TCP/UDP. This supersedes the 0.3.8 equivalence assumption.
Both role policies now require explicit IPv4 INGRESS TCP and UDP, ports 1-65535,
source 10.20.30.0/24 only. Admin/public rules stay unchanged. The exact existing
private protocol-0 rule is tolerated as a legacy rule but is neither recreated nor
counted toward TCP/UDP requirements. Public protocol-0 ingress is rejected.
No old rule is automatically deleted. Blank default egress retains its existing
ANY interpretation. The firewall request-format marker changes to private-tcp-udp-v2.

Run `bash run-infra.sh plan` from the AlmaLinux controller. Expected cloud delta:
add 2 firewall rules to each role firewall, no VM/network creation. Review the hash
before apply. No recovery helper is needed after the previously successful provisioning.
74 local tests passed, including exact four-rule migration on existing VMs, rejection
of public protocol-0 ingress, idempotence and source/port scopes. Live rule acceptance
and private TCP/UDP enforcement are still pending; local mocks do not prove connectivity.

After apply verify private TCP22 in both directions. ICMP is not added by this patch,
so ping is not the acceptance test for these transport rules. Validate UDP separately
before the planned VXLAN-based pod network; IP-in-IP/GRE and other CNI modes would
need separate explicit rules and review. Do not install kubeadm until node connectivity
is verified. Keep public SSH sessions/host-key verification intact.

## 0.3.14 uncertain private-rule POST (2026-12-07)

User's first Master private TCP range POST failed with the old generic transport/JSON
message. A subsequent complete rule read did not show the rule; the pending journal
is request_started with no receipt ID. This is an UNKNOWN outcome, not a proven
rejection. The old evidence must not be deleted or mislabeled as failed.

Transport errors now record only safe stage/status/exception-class metadata in
state/last-transport-error.json (0600), not response content, credentials or raw
exception values. POSTs still have no automatic retry.

For this exact pending Master private TCP rule, an explicit one-attempt helper is
available:

```bash
python3 retry_private_rule.py --retry-unconfirmed-rule
```

It requires both VMs and the existing firewall configuration to pass read-only
preflight, exactly one matching pending journal, private source CIDR, TCP and range
1-65535. It then independently re-reads the Master rules immediately before any
POST. If the exact rule exists, it archives the original uncertain journal and
returns without POST. If absent, the explicit command authorizes ONE identical
same-policy replay. The original is preserved in state/unconfirmed-private-rule-attempts,
not treated as a rejected request. A delayed original can still create a duplicate
identical rule; the command reports the number of matching rules, never broadens
source/ports or removes rules automatically. It does not call VM/network create APIs.

A new pending journal protects the replay; no automatic second POST is attempted.
After an accepted request it polls GET only for readback. After a response error it
also checks GET once, since a rule may have been accepted. If verification still
fails, keep state and report the output rather than repeating the helper or apply.
After success, run the main read-only plan again to review the remaining rules.

79 local tests passed, including no-POST reconciliation, one exact scoped replay,
no automatic replay after failure, rejected altered scope, original evidence
preservation and credential-free transport metadata. Real connectivity is still
unverified; no rule application success is claimed for this release.

## 0.3.15 transport port-range readback (2026-12-07)

User confirmed rule5dec7f2e-cb92-4fd4-920f-4dd914889096 matches the accepted Master
TCP1-65535 request but reads back as TCP0-0. Worker-to-Master private TCP22 returned
exit0; a temporary HTTP listener bound to 10.20.30.100:6443 returned HTTP200 from
Worker. Thus these two TCP ports are empirically working. This is not a complete
all-port test, and UDP/reverse-direction transport is still unverified.

TCP/UDP0-0 readback now canonicalizes to the requested unrestricted1-65535 range.
Restricted-port rules remain distinct, and protocol0 is still NOT ANY/TCP/UDP.
The simulated provider collapses full ranges to0-0 so tests match observed wire
shape. A range-normalized public/admin rule cannot match expected SSH22 permission.
The same UDP encoding is anticipated, not a live UDP connectivity guarantee; test
UDP separately before selecting/installing a VXLAN pod network.

Expected current plan: add1 rule to Master (UDP), add2 to Worker (TCP/UDP), no VM or
network operations. The existing matching TCP receipt is reconciled in verified
apply, without resubmitting its rule. Do not rerun replay/recovery helpers.
82 local tests passed, including the exact current Master receipt/readback shape,
three-rule-only remaining migration, transport range normalization and restricted
admin-port separation. Live acceptance of remaining rules is pending.
Stop the temporary Python HTTP server on Master with Ctrl+C before kubeadm setup.

## 0.4.0 host preparation (2026-12-08)

User independently verified private UDP8472 echo traffic in both directions after
successful firewall apply. Root SSH/routing and private TCP evidence are recorded.
Added SSH inventory, read-only check_nodes.yml, shared preflight, prepare_nodes.yml,
node_base/container_runtime roles, cgroup/CRI config filters and NODE_SETUP.md.
90 tests passed locally; YAML/Jinja syntax parsed. No live Ansible syntax check,
node preflight, apt installation, containerd restart or host-preparation idempotence
has been performed by the assistant. Those require the student's controller/key.
# 0.5.0 validation (2026-12-10)

Live evidence supplied by student: both nodes' preparation rerun finished
`ok=31 changed=0 unreachable=0 failed=0 skipped=2`. This is verified host
preparation idempotence, not Kubernetes cluster readiness.

New stage tests cover locked image identity/version/component completeness,
official pause test digest, refusal of wrong platforms/digests, validated cache
reuse, corrupted cache rejection and atomic export interruption handling.
The full local unittest suite passes 97 tests. YAML/Jinja/conditional syntax
checked for 16 YAML files, plus Python AST parsing. These checks do not replace
Ansible's syntax-check or live APT/Docker/containerd verification on Linux.

Key/provenance and image digests downloaded over verified HTTPS from official
OpenSUSE and the recorded Kubernetes Git commit. Only the pause test image has
been pulled on the real controller so far. The new playbooks do not init/join,
deploy a CNI, reset nodes or configure public access.

# 0.5.1 APT source rendering correction

Local result: all 100 tests passed. All 17 YAML files, Jinja templates/expressions
and Python syntax parsed successfully.

The first live installation exposed malformed APT source text written by 0.5.0.
SSH and node/runtime checks succeeded. Package-facts failed before any Kubernetes
installation task. APT's secondary package-manager detection error is not a
diagnosis of a missing Python apt library.

0.5.1 supplies a shared source template and scoped repair play, replaces inline
newline escapes for kubelet configuration and image receipts, and adds three
rendering/repair regressions. Linux Ansible syntax and live execution still need
student verification. No remote repair was performed by the assistant.

# 0.5.2 archive completeness regressions

Local verification: 104 tests passed. All 17 YAML files plus Jinja templates,
conditional expressions and Python syntax parsed. No live Docker re-export or
Linux containerd import was performed by the assistant.

Student evidence establishes successful package installation and six successful
image imports on both nodes. The etcd tar had an OCI index but lacked the config
and layer members named in its Docker manifest. No cluster init/join has run.

New regressions reject missing config/layers, wrong config platform or canonical
tag, even when a cached archive's recorded SHA256 matches. Invalid export output
cannot replace a previous archive. Export arguments explicitly select Linux
amd64. Image-status parsing rejects incomplete and wrong-tag rows.

# 0.5.3 direct registry rebuild

Live Windows validation completed: fetched the actual etcd amd64 manifest/config
and all 17 layers with descriptor hash/size checks; built and validated a complete
22,384,640-byte canonical-name OCI archive. This tests the real HTTPS download
and archive construction without Docker. It does not establish a successful
AlmaLinux run or containerd import. All 17 YAML files and Jinja/Python syntax also
passed local parsing.

All 109 local unit tests passed, including the authenticated index -> amd64
manifest selection, rejecting altered index bytes, complete OCI archive assembly,
corrupt blob rejection/cache reuse, one-time token refresh on HTTP 401 and stripping
bearer credentials on redirects.
Full live etcd reconstruction on AlmaLinux and containerd import are still pending.

# 0.6.0 cluster bootstrap checks

All 114 local unit tests pass; all 21 YAML files (including the multi-document
vendor manifest), Jinja templates/conditions and Python syntax parse. Official
GHCR platform-index digests were recorded and both Flannel amd64 manifests/configs
were fetched and hash/size verified through the mirror on Windows. The first
config request timed out; a retry succeeded. Complete Flannel layer downloads,
Ansible's Linux syntax-check, kubeadm config validation and live bootstrap still
require execution on the student's controller/nodes.

Core-image preparation idempotence is now student-verified on both nodes. Cluster
init/join and CNI are still pending. Local coverage includes both containerd config
versions/quote styles/indentation for sandbox edits, preserving systemd cgroups,
idempotent config rendering, private kubeadm endpoints and node IPs, CA pinning,
offline image policies, locked vendor manifest/interface and credential cleanup.

# 0.6.1 admin-address update checks

Local result: 116 tests passed. Updated cloud YAML parsed with all five expected
distinct /32 addresses. This is local validation, not a claim of cloud mutation.

New regression provisions a synthetic existing two-VM environment, adds the fifth
admin /32 and verifies exactly three firewall-rule POSTs: SSH22 on both roles and
6443 on Master. No server/network/firewall creation is submitted by that update.
A repeated apply submits nothing. Empty, duplicate and excessive lists are rejected;
existing private/subnet/admin-port isolation regressions remain applicable.
Live cloud apply and new-connection reachability are still pending.

# 0.6.2 existing-only access update regressions

Local result: 125 tests passed. All 21 YAML files, Jinja templates/conditions and
Python syntax parsed; the updated Bash wrapper passed syntax checking.

Coverage adds retired/unavailable catalog independence, three-rule-only mutation,
idempotence, full/access hash separation, same-count rule drift hash invalidation,
missing/foreign resources and baseline drift rejection, independent mutation-path
and payload guards, unknown POST blocking and accepted-receipt reconciliation.
No live cloud mutation was performed by the assistant.

# 0.6.3 SSH transport checks

Local result: the 127-test full suite passed; the two route-specific tests were
rechecked after the BatchMode option was added. All 21 YAML files and Jinja/Python
syntax parsed. OpenSSH's `ssh -G` accepted the rendered options and showed the
expected host-key alias/proxy command without opening a network connection.

Coverage verifies inventory/private target, unchanged public identity, rendered
outer/proxy argument boundaries, explicit local key selection, both-hop strict
host-key checks, public host-key alias and disabled agent forwarding. Certificate
SAN and managed node identity rendering retain the public IP independently of
the SSH endpoint. Live nested SSH and cluster bootstrap are not yet verified.

# 0.6.4 runner lifecycle checks

Local result: all 133 tests passed. All 21 YAML files and Jinja/Python syntax
parsed; run-cluster.sh passed Bash syntax checking. Runner tests used fake auth
and Ansible commands; no actual VM authentication/bootstrap was claimed.

Six isolated Bash executions use fake ssh-agent/ssh-add/Ansible CLIs, with a PATH
assertion preventing real auth/network tools from being invoked. Coverage checks
check-only behavior, bootstrap ordering/shared agent, failure propagation, wrong
fingerprint rejection, cancelled unlock and cleanup of only the created agent.
These local checks do not prove authentication to the actual VMs.


## 0.7.0 network smoke checks (2026-12-17)

- Student bootstrap and subsequent kubectl confirm both private-IP nodes Ready,
  all listed system/Flannel pods Running and zero restarts.
- 142 local tests passed, including two-way destination-specific HTTP planning,
  private node identity/version/readiness checks, rejection of foreign resources
  and misleading pod placement/IPs, rendered probe security, explicit cleanup
  scope, shell/Jinja escaping, Docker Hub mirror mapping and smoke SSH-agent gating.
- Parsed 23 Python files with Python 3.9 grammar, 22 YAML files, five Jinja
  templates and 126 conditional expressions. Bash syntax passed.
- Official Docker Hub index SHA256 and its unique amd64 descriptor checked;
  official selected manifest/config digest and size also verified over HTTPS.
  Windows mirror downloads timed out; full BusyBox archive and live cluster
  traffic checks still await the student's AlmaLinux execution.
- No cloud mutations or remote cluster commands were run by the assistant.
  Package contains code/public provenance only, no credentials/generated archives.

## 0.7.1 reuse of the existing diagnostic-capable image

Student confirmed the actual Flannel image provides nc, nslookup, sh, timeout,
wc and wget; httpd was not listed. The BusyBox mirror download had failed before
creating a manifest, so the original smoke playbook was not run.

147 local tests passed. New checks execute the fixed HTTP responder against
real request bytes under Bash with isolated wc/cat helpers: correct destination
body, complete 32768-byte payload, Content-Length/CRLF framing, rejection of
unrecognized paths/methods and excessive headers. Template tests verify the
embedded handler and offline Flannel image selection. Existing ownership,
placement, DNS/HTTP plan and SSH-agent regressions remain green.

23 Python files parsed with Python 3.9 grammar, 22 YAML files, five Jinja templates
and 127 conditional expressions parsed. Bash syntax passed for the runner,
handler and both rendered pod startup scripts. Actual nc listening and the
Kubernetes smoke run await student execution. No new image download is required;
only the existing CNI bundle is verified and reused. No cloud changes were made.

## 0.7.2 empty reserved-resource discovery

Student's successful kubectl get --ignore-not-found query returned empty stdout
when no reserved probe objects existed. The previous unconditional JSON parse
failed before probe creation. The playbook now normalizes empty/whitespace stdout
once into an empty items list and uses that same inventory for ownership checking
and the old-pod removal condition. The successful command remains a prerequisite.

150 local tests passed. New regressions evaluate the actual normalization and
removal expressions using native Jinja values: empty and whitespace output,
explicit empty JSON lists, preserved populated inventory, rejection of foreign
ownership, invalid nonempty JSON and malformed list schema. Static parsing passed
for 23 Python files (3.9 grammar), 22 YAML files, five templates and 127 conditions.
Actual cross-node smoke results still await student execution; no cloud or cluster
mutations were executed by the assistant. Existing owned namespace may be reused.

## 0.7.3 successful network evidence and future fact compatibility

The student reported the complete live smoke pass, cleanup and successful local
evidence write. A deprecation warning identified injected ansible_date_time.
The evidence expression now uses hostvars[inventory_hostname].ansible_facts to
retain the source node timestamp even when the copy task delegates to localhost.
151 local tests passed, including rendering the actual evidence expression with
no injected facts and no delegate timestamp facts. Real live results are recorded
in 09_kubernetes/network-smoke-result-2026-12-17.md. No repeated remote run was
performed or required for this timestamp compatibility change.

## 0.13.0 health automation (2026-12-18)

Ten new health tests passed with native Bash, a real loopback HTTPS server and
isolated SSH fixture: success, HTTP404, HTTP200 bad JSON, SSH failure, malformed
internal JSON, IP SAN mismatch, missing-public-certificate retrieval, unsafe path
refusal, invalid URL refusal and foreign Deployment refusal. The real Arvan run
of health_check.sh remains pending; these results do not claim live SSH checks.
The student's prior independent monitoring check did pass with zero retries and
981 MiB available Worker RAM; see 08_observability/check-result-2026-12-17.md.
