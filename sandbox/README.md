# Sandbox
Untrusted repositories run only in disposable containers: `docker compose run --rm nirl <cmd>`.
Defaults: network_mode none, read-only rootfs, tmpfs /tmp, 2 GB RAM, 2 CPU, pids 256,
cap_drop ALL, no-new-privileges, user nobody. SSH keys and GitHub tokens are never mounted.
LIMITATION: the lab VM used for v1.0 has no Docker daemon, so sandbox isolation was
configured and documented but not executed there; the experiment runner's rlimits/timeouts
and credential stripping were the active layer. Verify on a Docker host before E3/E4 runs.
