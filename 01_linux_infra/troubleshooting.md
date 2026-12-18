# Incident: Master private IP missing

The live health checker detected an API timeout although external application
HTTPS remained healthy. Diagnostics found the private static address absent at
runtime, a wrong public route to that address, and a healthy API through loopback.
Guarded reconfiguration of eth0 restored the existing address; all API readiness
checks and both nodes then passed. The full evidence, command scope and unknown
underlying cause are recorded in
[private IP recovery](../02_network_security/private-ip-recovery-2026-12-18.md).
The subsequent [four-case live health verification](../03_bash_automation/health-result-2026-12-18.md)
passed. Do not interpret a working data-plane endpoint as proof of control-plane
availability. Preserve failed command evidence when documenting a later recovery.
