# Add the controller's new public address - 0.6.2

Status update: the student has successfully applied this access plan and the cloud
API verified the five-address policy. Worker public SSH still timed out; the
prepared private management route is documented in PRIVATE_SSH.md. Do not repeat
the same access apply merely because the public connection times out.

## Existing-resource-only access mode

The 0.6.1 full provisioning plan failed offer-catalog validation before any POST:
`Selected flavor resources changed/unavailable`. This does not establish a change
to either existing guest's hardware. Updating access does not need a current offer
for buying a VM. Use the new access mode below instead of the full provisioning
plan for this request.

Access mode reads/verifies the existing network's project marker, subnet and
ownership; both role firewalls and their AZ-scoped identities; and both idle ACTIVE
VMs with their expected image/flavor IDs, SSH-key alias, network and firewall
attachments. It does not query VM-offer catalogs, image availability, new prices or
the registered-key catalog. It cannot create/replace/delete servers, networks or
firewalls. Its independent POST guard permits only exact desired admin ingress
requests on the two verified firewall IDs. Missing non-admin baseline rules stop
the run rather than triggering unrelated repairs. Unexpected existing rules stop
the run as before.

The plan scope is `existing-admin-access-v1`. It includes exact `rule_additions`,
resource IDs and a scope-specific review hash. A full-provisioning hash cannot
authorize access apply; a new plan is required after any change. Current compute
prices are deliberately not quoted in this mode. Running VM billing is not inspected
or modified. Unknown POST journals remain protected; no automatic mutation retry.

Student reported HTTP egress IPv4 147.135.40.97. After reloading the existing SSH
key, Master returned pong; Worker still timed out on TCP22. Thus Master key
authentication is working, but Worker public transport is not yet verified from
this connection. The address change is not by itself proof of every timeout's
cause. The new address is explicitly authorized by the student for admin access.

The prior four /32s stay allowed. 147.135.40.97/32 is appended in vars/cloud.yml.
The former exact-four validation is replaced by 1-16 distinct public IPv4 /32s;
empty, duplicate, excessive, private and broad subnet scopes remain rejected.

## Temporary route

Switch to one of the already allowed connections, retaining the same terminal's
SSH-agent environment where possible. Test both nodes from AlmaLinux:

```bash
cd ~/devops-final-project/06_ansible
ansible k8s -i inventory/hosts.yml -m ansible.builtin.ping -T 10
```

If the terminal changed, unlock the same key again with ssh-add (or start an
agent first if there is no usable agent). A Worker timeout that persists from a
confirmed allowed connection needs cloud/host/network investigation, not another
key regeneration. Never replace/delete the project's existing key for this issue.

## Persistent addition via Ansible

Unpack ansible-access-update-0.6.2.zip over the existing home-directory project.
It retains bootstrap code and does not overwrite controller artifacts/state.
No init/join task is run by these commands:

```bash
cd ~/devops-final-project/06_ansible
bash run-infra.sh plan-access
```

Enter the existing Arvan machine-user API key only at its hidden local prompt.
The plan is read-only in the cloud. For the existing verified infrastructure and
no pre-existing new-address rules, the expected delta is:

- add two TCP ingress rules on rahmati-devops-master: 22 and 6443 from 147.135.40.97/32;
- add one TCP ingress rule on rahmati-devops-worker: 22 from 147.135.40.97/32.

Do not apply a plan proposing VM/network/firewall creation or other changes for
this access-only request; inspect why the expected existing resources were not
found. Preserve all state and journals. Use only the new plan's SHA256 with:

```bash
bash run-infra.sh apply-access PLAN_SHA256
```

After verified apply, return to the new connection and test both nodes again.
HTTP egress as reported by ipify can differ from SSH egress with policy routing or
proxies; if needed, the Master can report the actual SSH peer using the standard
SSH_CONNECTION environment variable. Do not assume the cloud rules have been
applied merely because the new address appears in this configuration file.

The v0.6.0 bootstrap workflow remains the next cluster step once both nodes return
pong. No new VMs, disks, public /0 SSH rules, CNI or private-network policy changes
are requested by this update.
