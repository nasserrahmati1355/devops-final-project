# Student-observed Docker result - 2026-12-17

Source: supplied output from verify_local.py 0.8.0 on the AlmaLinux controller.
The assistant did not run a remote Docker daemon.

- The test image built using the cached official Python base and local hashed wheels.
- All nine API tests passed inside the network-isolated restricted test container.
- The final image built as rahmati-task-api:0.8.0, using cached build layers.
- The verifier reported successful real HTTP checks and Docker HEALTHCHECK.
- The temporary runtime container and generated key file were removed.
- Evidence was saved at 04_application/artifacts/local-check.json on AlmaLinux;
  the full JSON contents were not supplied.

Build output identifiers (these are different OCI objects):

| Object | SHA256 |
| --- | --- |
| Runtime platform manifest | 9f3282bd8b1a90a3f8ac11a4dea485066e504bb4877258d1ff5bb5372ec8d1b2 |
| Runtime config | 1b6f1e087ae37ea3c76fa7f37690323d43e963b4eb4db73277f2ac9e6f75e7cb |
| Runtime OCI index | a6c1926fec181b9b52cb08ce08087e5d675b7402c0e10dd4c40f54d76afa75b9 |

Registry publication and Kubernetes deployment are still pending. Do not treat
these local build identifiers as evidence of a published GHCR image.
