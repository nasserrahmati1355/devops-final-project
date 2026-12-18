# HTTPS stage: deployed and verified

The student has now supplied a complete Worker image pull, empty host TCP80/443
listener output and an empty IngressClass list. Implementation and local validation
were prepared in 0.11.0; follow [HTTPS_SETUP.md](HTTPS_SETUP.md). The student's
actual play has now passed public certificate/IP checks, HTTP redirect and all
tested production endpoints; see [evidence](https-result-2026-12-17.md).

The internal production release is verified in `rahmati-app-prod`, with Service
ClusterIP `10.103.23.118` on port 8080. This stage exposes its standard
Kubernetes Ingress through the existing Worker's public IPv4 `95.38.177.1` and
TCP ports 80/443, using the existing VM and no paid cloud load balancer.

Candidate image metadata is locked in `traefik-image-candidate.json`:
official Docker image `library/traefik:v3.8.2`, unique Linux amd64 manifest and
config SHA256 independently checked. This records metadata validation only;
the Worker pull is now verified. Host listeners were absent; public network access
to the listener has now passed external HTTPS verification from AlmaLinux.
The newer GitHub v3.8.3 release was observed but its image tags returned 404 from
Docker Hub during preparation; the available v3.8.2 image is the download probe.

Preflight checked listening processes on Worker TCP80/443, existing cluster
IngressClasses and ability to pull the candidate digest there. The deployed
TLS certificate includes the public IP as an IP subjectAltName. The assignment
permits a self-signed certificate. Successful final verification explicitly
trusted the exported public certificate and validated the IP.

Traefik references for implementation:

- [Kubernetes Ingress provider](https://doc.traefik.io/traefik/reference/install-configuration/providers/kubernetes/kubernetes-ingress/).
- [Default TLS certificates for clients without matching SNI](https://doc.traefik.io/traefik/reference/routing-configuration/http/tls/tls-certificates/).
- [Candidate release](https://github.com/traefik/traefik/releases/tag/v3.8.2).
