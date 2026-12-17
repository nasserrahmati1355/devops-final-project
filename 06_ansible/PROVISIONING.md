# Arvan infrastructure: plan first, then apply

This is a project-specific Ansible module, run locally on the student's AlmaLinux
controller. Only Python's standard library and the existing Ansible installation
are needed. No sudo, additional collection, private key upload or stored API key
is required. Settings are in vars/cloud.yml. The private key stays on AlmaLinux.

## Target and access

Two eco-2-2-0 instances, each with 2 vCPU, 2048 MiB RAM, 30 GB root disk and Ubuntu
24.04, in Bamdad (ir-thr-ba1), region ir-central1. Both get public IPv4 with IPv6,
backup and failover disabled. The API allocates public connectivity through
enableIpv4; no public210/public203 network ID is guessed or attached manually.
The single explicitly attached network is the dedicated private subnet.

Private network: rahmati-devops-private, 10.20.30.0/24, DHCP enabled and no gateway.
The public interface supplies the default route. Planned Kubernetes pod/service
CIDRs are 10.244.0.0/16 and 10.96.0.0/12. Existing subnet overlap stops the run.
Public and private interface addresses/routing still require verification after boot.

Dedicated firewalls are rahmati-devops-master and rahmati-devops-worker. Existing
Default/CDN firewalls are never modified. New firewalls have default rules disabled.

| Access | Master | Worker |
| --- | --- | --- |
| SSH TCP 22 | Four configured admin /32s | Four configured admin /32s |
| Kubernetes API TCP 6443 | Four configured admin /32s | No public rule |
| HTTP/HTTPS TCP 80/443 | No public rule | Internet IPv4 |
| Node communication | All protocols within 10.20.30.0/24 | Same |
| Outbound | All IPv4 | All IPv4 |

Admin CIDRs: 51.81.168.118/32, 77.237.76.83/32, 91.92.130.250/32,
93.118.140.167/32. The private subnet is a trusted node network. There is no public
NodePort range, etcd, kubelet, Prometheus or Grafana rule. Public IPv6 is disabled.
Security groups are not substitutes for Kubernetes NetworkPolicy or host hardening.

## Plan (read-only cloud access)

```bash
cd ~/devops-final-project/06_ansible
bash run-infra.sh plan
```

The wrapper prompts for the API key invisibly and unsets its environment variable
on exit. It first runs Ansible syntax checking. The plan re-reads live catalogs,
verifies the registered key against the student's SHA256 fingerprint, checks current
price, checks resource name collisions, and identifies exactly what is missing.
GET requests use TLS verification and reject redirects. v1 is used for AZ-scoped
server/network/key reads; v3 is used for other reads and creation. Unknown API
envelopes cause a failure, never an inferred empty list.

Plan writes only local files in artifacts/infrastructure, which is ignored by Git.
plan.json contains a plan_sha256 review hash. Existing files and the state directory
are private (0600/0700). Ansible --check also only plans cloud changes.

The daily compute cap is 934560 IRR (93456 toman) for the two VMs together. A price
above this stops the run. This cap covers compute only: verify IPv4, traffic, tax,
disk/network and other applicable charges in the panel before apply. A successful
plan is not a capacity reservation, a full billing quote, or a tested cloud deployment.

## Apply (creates resources and starts billing)

After reviewing the generated plan and costs, execute with its actual hash:

```bash
bash run-infra.sh apply REPLACE_WITH_REVIEWED_PLAN_SHA256
```

The module recomputes the plan before its first POST. Any drift in settings,
price, existing resource IDs or planned operations invalidates the review hash.
It creates and verifies the private network, then each dedicated firewall and its
rules, and only then the two VMs. No automatic destruction, replacement, resizing,
rebooting, API key creation or secret modification is implemented.

The script waits up to five minutes per VM using read-only GETs. It verifies the
VM's image, flavor, SSH key, network and firewall attachment. It reports only
resource names, IDs and addresses; full v1 objects may contain passwords and are
never returned. resources.json is local metadata, not yet a Kubernetes inventory.
After success verify private IPs, public IPs, routes, SSH host fingerprints through
the provider console, key login and private node communication before installing
Kubernetes. Do not disable SSH host-key checking.

## Repeated runs and interrupted requests

Runs are locked on this controller. Use this controller and state directory as the
single writer. Do not run separate provisioning copies/controllers concurrently.
Existing project resources are checked and reused; unknown firewall rules or VM
configuration drift stop the run. The code never removes existing rules. Do not
rename an unrelated resource to a project resource name.

Each POST is journaled before submission and is never retried automatically. If a
request times out or a resource is not yet visible, it may still have succeeded.
Inspect the cloud panel and artifacts/infrastructure/state/pending-*.json first.
These files contain request metadata, not API keys. Do not delete the state directory.
If the resource becomes visible with the exact configuration, a new plan/apply
can reconcile it. If the pending operation is still absent, execution stops before
a duplicate POST. Only after confirming in the provider panel/audit trail that the
request was rejected and did not create a resource, archive that individual pending
file outside the state directory, regenerate and review the plan, then retry.
An HTTP rejection may also leave a journal intentionally. No automatic cleanup
removes billable resources after a partial failure; inspect and manage them explicitly.

## Validation and sources

Tests exercise a simulated provider: read-only plans, configuration/budget checks,
key verification, rule restrictions, idempotent repeat apply, changed-plan refusal,
unknown response rejection, drift/collision checks and ambiguous POST protection.
Static checks are not proof the live creation endpoints accept every payload.
The existing discovery has been run by the student; creation has not been tested.

Official specifications inspected 2026-12-05:
- https://www.arvancloud.ir/api-docs/iaas-3.0.0.yaml
- https://www.arvancloud.ir/api-docs/iaas-1.0.json


## 0.3.1: recover the confirmed initial HTTP 400

The first live network POST received HTTP 400; 0.3.0 suppressed its response body.
The cause is still unknown. No payload change is guessed and no firewall/VM POST
was reached. Future HTTP errors save bounded, redacted standard validation fields
in state/last-api-error.json (0600), never headers, credentials or resource data.

For this specific user-confirmed 0.3.0 HTTP 400, run:

```bash
python3 recover_network.py --previous-http-400
```

This command is NOT for a timeout, missing response, or unknown prior HTTP status.
It prompts invisibly for the API key and takes the same single-controller lock.
It reads the last plan configuration and performs fresh read-only preflight checks.
If the exact network exists, no POST is sent. Otherwise it requires no project VMs
or firewalls, exactly one original network journal with the exact payload, and an
empty project-network lookup. It archives that known-rejected journal (never deletes
it), journals one new request and sends that same network POST once. If successful,
it creates only the authorized project network; applicable network charges may begin.
If rejected, it prints the sanitized API validation details for diagnosis. No automatic
POST retry, firewall creation or VM creation occurs. Keep the new pending journal.
After success, regenerate the main plan; the previous review hash is no longer valid.

## 0.3.2: allocation pool fix (2026-12-06)

The student's captured HTTP 400 response identified NET_ALLOCATION_POOL_REQUIRED.
DHCP was enabled but the create payload omitted dhcpRange. Both normal apply and
network recovery now use one shared payload builder and supply
`dhcpRange: "10.20.30.10,10.20.30.250"`. Config controls project_dhcp_start and
project_dhcp_end are in vars/cloud.yml and included in infrastructure.yml serialization.
The module validates ordered IPv4 host addresses inside the subnet, and verifies
allocation_pool/allocation_pools/allocationPools on network readback before reuse.

The comma-separated string format is based on the official Arvan provider's
resourceSubnetCreate implementation (DHCP from/to joined by a comma):
https://github.com/arvancloud/terraform-provider-arvan/blob/main/internal/service/iaas/resources/resource_subnet.go
The v3 OpenAPI specification names the corresponding string field dhcpRange.
The new payload has not yet been accepted by the student's live API.

For this recorded rejection, use the same explicit command:
`python3 recover_network.py --previous-http-400`.
The recovery helper additionally requires state/last-api-error.json to report
HTTP 400, POST /v3/networks and NET_ALLOCATION_POOL_REQUIRED. It accepts only the
original pending payload lacking a pool, archives it, and sends ONE corrected
network request. This supersedes 0.3.1's same-payload diagnostic replay. It will
not retry a corrected pending request, a different error, or an unknown outcome.
After a successful network creation, run the main plan again for the remaining
firewalls and VMs, and use only that new reviewed plan hash.

## 0.3.3: provider stores ownership marker on subnet

The user supplied readback and matching creation receipt proving that the corrected
network request succeeded. Network ID bad20ad9-659a-4443-8375-2a1ff6c26b4c has
subnet ID 0c296a4f-1730-447d-8c21-8b4e7dbff838. Network description is empty;
the subnet description contains the exact project ownership marker. The subnet
network_id matches the parent ID, its name matches, DHCP is true, gateway is null,
and its CIDR and allocation pool match the intended configuration.

Ownership validation now accepts the marker either on the network itself, or on
a subnet with matching name and parent network_id/networkId. It still requires a
single subnet, matching CIDR/pool, DHCP enabled and no private default gateway.
No network replacement or metadata rewrite is needed. The simulated provider now
uses the observed subnet-level description behavior.

Next command: `bash run-infra.sh plan`. Do not replay recover_network.py.
The existing response_received journal may still be counted as one pending request;
normal apply verifies/reuses the network and then reconciles that journal without
sending another network POST. Review the new plan hash for remaining resources.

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
# Existing-only admin access updates (0.6.2)

For the authorized fifth admin address, use `bash run-infra.sh plan-access` then
`bash run-infra.sh apply-access PLAN_SHA256` after reviewing the exact rules.
This path verifies existing project resources and cannot create/replace them;
new-VM offer availability/pricing is not a prerequisite. See ACCESS_UPDATE.md.
The original plan/apply modes retain all provisioning catalog/budget checks.

