# Worker management through the existing Master - 0.6.4

## Preferred session-scoped runner

The first live 0.6.3 ping failed authentication at Master again; the proxied
Worker then reported a closed UNKNOWN-port connection. This does not establish
a failed Worker key check, since the first SSH hop did not authenticate.

Use the runner instead of relying on SSH-agent variables from an earlier chat
turn or terminal. It creates a dedicated child-process agent, unlocks the existing
project key with a two-hour maximum key lifetime, verifies the pinned project
fingerprint, and runs all commands with that same agent environment. The passphrase
is entered directly into ssh-add's local prompt, not saved to a project file or
environment variable. EXIT cleanup closes only this new agent and preserves the
actual success/failure status. The caller's existing agent environment is retained.

On AlmaLinux after unpacking ansible-ssh-session-0.6.4.zip:

```bash
cd ~/devops-final-project/06_ansible
bash run-cluster.sh bootstrap
```

This first syntax-checks bootstrap, then unlocks/verifies the key, requires both
inventory hosts to return pong, and finally runs bootstrap. A key/ping failure
stops before init/join. The private Worker route from 0.6.3 is retained. Actual
two-hop login and cluster bootstrap are still pending verification.

For a connectivity-only run:

```bash
bash run-cluster.sh check
```

Each invocation unlocks its own agent. Use `bootstrap` for the subsequent build;
direct Ansible commands after the runner exits use the caller's previous agent,
not the runner's now-closed agent. No global shell startup files are modified.

Student verified Master SSH_CONNECTION reports source 77.237.76.83, even though
the controller's HTTP egress reported 147.135.40.97. The five-address cloud admin
policy has been applied and API-verified. Worker public TCP22 still timed out;
the exact public-path cause has not been established. Master successfully opened
the Worker's private TCP22 at 10.20.30.234 immediately. This proves TCP transport,
not yet the new nested SSH authentication.

The inventory now manages Worker via this route:

    AlmaLinux -> root@95.38.186.205 -> root@10.20.30.234

The local SSH client authenticates both connections with the existing project key.
The proxy command uses SSH TCP forwarding (`-W`); the key stays on AlmaLinux and
agent forwarding is disabled for both hops. The Worker's host key is checked using
its previously trusted public-address alias 95.38.177.1. Both SSH clients retain
StrictHostKeyChecking=yes. No public host key is automatically accepted or replaced.
The Master must permit this SSH TCP forwarding; the actual new connection still
needs a live test. No new VM, guest address or cloud rule change is made here.

`ansible_host` is now the Worker's private connection target. `node_public_ip`
preserves the real public IP separately for identity/reporting. Bootstrap markers
and certificate SAN rendering use this public identity rather than accidentally
recording a transport address. Kubernetes node IPs and eth0 stay unchanged.

After unpacking ansible-private-ssh-0.6.3.zip on AlmaLinux, in the same terminal
where the existing key has been unlocked:

```bash
cd ~/devops-final-project/06_ansible
ansible k8s -i inventory/hosts.yml -m ansible.builtin.ping -T 20
```

Both hosts should return pong. If the local SSH agent is unavailable, start one
and add the existing ~/.ssh/devops-final-project key; do not create a new key.
The proxy's BatchMode makes a missing loaded key fail rather than blocking for
an interactive nested SSH prompt. If a host-key check fails, retain the existing
trust database and verify the actual host fingerprint before making changes.

Once both hosts pass, continue the already prepared cluster bootstrap:

```bash
ansible-playbook -i inventory/hosts.yml bootstrap_cluster.yml --syntax-check
ansible-playbook -i inventory/hosts.yml bootstrap_cluster.yml
```

The previously downloaded Kubernetes and Flannel artifacts remain reusable.
Cloud access-only plan/apply is unaffected by this inventory route. The public
Worker SSH timeout remains a separate connectivity issue; successful management
over the private route does not prove the public path has been fixed.

OpenSSH reference: https://man.openbsd.org/ssh_config (ProxyCommand, HostKeyAlias,
IdentitiesOnly and ForwardAgent).
