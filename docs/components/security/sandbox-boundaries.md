
# Sandbox Security Boundaries

## Overview

The SDK currently provides two sandbox backends:

- Linux Bubblewrap
- Docker/Podman OCI containers

Both provide isolation controls, but their security boundaries differ.

## Filesystem isolation

### Bubblewrap

- Selected system runtime directories are mounted read-only.
- The requested workspace is mounted read-write at `/workspace`.
- `/tmp` uses a separate temporary filesystem.
- The sandbox root is assembled from explicitly configured mounts.

The host runtime directories remain visible to the sandbox in read-only form.

### OCI

- The container root filesystem is read-only.
- The requested workspace is mounted at `/workspace`.
- `/tmp` uses a separate tmpfs.
- The workspace mount uses private propagation.

The container runtime and host kernel remain part of the security boundary.

## Network isolation

### Bubblewrap

- `--unshare-all` disables network namespace sharing by default.
- `--share-net` explicitly enables network namespace sharing.

### OCI

- `--network=none` disables container networking by default.
- `--network=bridge` enables bridge networking when requested.

Network isolation depends on host and runtime configuration.

## Environment isolation

### Bubblewrap

- The sandbox environment is cleared using `--clearenv`.
- A controlled base environment is constructed.
- Validated request variables are added explicitly.

### OCI

- Request environment variables are passed through explicit `--env` arguments.
- Host environment variables are not explicitly forwarded through these arguments.

Container image-defined environment variables may still exist. OCI `--env` does not clear environment variables declared by the image.

## Resource limits

### Bubblewrap

- Execution timeout is enforced by the backend.
- Output is bounded.
- Memory and CPU resource limits are not currently enforced.

### OCI

- Execution timeout is enforced by the backend.
- Output is bounded.
- Memory limit, CPU quota and process count are configured.
- CPU-time limits are unsupported.

## Security limitations

These backends are not equivalent to dedicated virtual machines.

The SDK does not currently guarantee:

- Protection against every kernel vulnerability.
- Complete isolation from all host filesystem information.
- Elimination of every possible container escape.
- CPU-time enforcement on both backends.
- Identical isolation behavior across operating systems.

Use hardened host environments and trusted container images.
Do not treat sandboxing as a replacement for application-level authorization.
