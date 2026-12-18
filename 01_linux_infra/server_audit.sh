#!/usr/bin/env bash
# Read-only audit of the two known project nodes; no credentials or environment dump.
set -uo pipefail
audit_hostname=$(hostname)
case "$audit_hostname" in
  rahmatik8smaster01) audit_private='10.20.30.100/24'; audit_public='95.38.186.205/23' ;;
  rahmatik8sworker01) audit_private='10.20.30.234/24'; audit_public='95.38.177.1/23' ;;
  *) echo 'Refusing to audit a host outside this project' >&2; exit 2 ;;
esac
audit_failed=0
audit_read() {
  printf '\n=== %s ===\n' "$1"
  shift
  if timeout 10 "$@"; then
    return 0
  else
    audit_rc=$?
    printf 'AUDIT COMMAND FAILED: exit=%s\n' "$audit_rc"
    audit_failed=1
  fi
}
printf 'AUDIT UTC=%s HOST=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$audit_hostname"
audit_read 'OS release' cat /etc/os-release
audit_read 'Kernel' uname -r
audit_read 'Uptime and load' uptime
audit_read 'CPU count' nproc
audit_read 'Memory' free -m
audit_read 'Root filesystem' df -h /
audit_read 'IPv4 addresses' ip -4 -brief address
audit_read 'IPv4 routes' ip -4 route
audit_read 'Listening TCP sockets' ss -lnt
audit_read 'Required services' systemctl is-active containerd kubelet systemd-networkd
audit_read 'Swap' swapon --show
audit_read 'IPv4 forwarding' cat /proc/sys/net/ipv4/ip_forward
audit_read 'Bridge IPv4 filtering' cat /proc/sys/net/bridge/bridge-nf-call-iptables
if ip -4 -o address show dev eth0 | grep -Fq "inet $audit_private" &&
   ip -4 -o address show dev eth1 | grep -Fq "inet $audit_public"; then
  echo 'PASS expected private and public interface addresses'
else
  echo 'FAIL expected private/public interface address missing'
  audit_failed=1
fi
if [[ "$audit_failed" == 0 ]]; then
  echo 'AUDIT: PASS'
else
  echo 'AUDIT: FAIL'
fi
exit "$audit_failed"
