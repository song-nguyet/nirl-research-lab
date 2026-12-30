# Sandbox — fail-closed policy (NIRL v3)

Policy version: `nirl-sandbox-policy/3.0.0`
(`core/experiment_runner/sandbox.py::POLICY_VERSION`; every run result carries it).

## Rule

Untrusted / original-repository code runs **only** inside a disposable Docker
container via `core.experiment_runner.sandbox.run_untrusted(...)` (usually
through an adapter in `core/adapters/`). There is **no host fallback**:

- Docker CLI missing, daemon unreachable, or the image not already present
  locally (pulling is disabled, `--pull never`) ⇒ nothing is executed, on the
  host or anywhere else. The result is `status="NOT_RUN"` with a human-readable
  `reason`, the `policy_version`, and `image_digest=None`.
- A `NOT_RUN` result must be recorded as exactly that in evidence. It is never
  a pass, never a fail of the code under test, and never silently retried on
  the host.
- Adapters additionally refuse to run (`NOT_RUN`) until the snapshot verifies
  against its SHA-256 manifest (`verify_source`).

## Container configuration

`docker run --rm --pull never` with:

- `--network none` — no network egress or ingress.
- `--read-only` rootfs, `--tmpfs /tmp:rw,noexec,nosuid` (256 MB).
- Source snapshot mounted read-only at `/source:ro`; artifacts read-write at
  `/artifacts:rw`. The artifact dir may not be inside the source tree.
- `--user 65534:65534` (nobody), `--cap-drop ALL`,
  `--security-opt no-new-privileges:true`.
- `--memory 2g --memory-swap 2g --cpus 2 --pids-limit 256`, wall-clock timeout
  with process-group kill.
- Minimal in-container env (`HOME`/`TMPDIR`/`PYTHONHASHSEED`/
  `PYTHONDONTWRITEBYTECODE`). Host credentials, SSH keys, GitHub tokens and
  the Docker socket are **never** mounted or passed through; mounting `/`,
  `/etc`, `/root`, `/home`, `/run` or a directory containing `docker.sock` as
  source is refused.
- Images should be pinned by digest (`name@sha256:<digest>`); the digest of
  the image actually used is recorded in the result.

Defaults live in `DEFAULT_POLICY` and can be overridden per call, but the
isolation flags above are not policy-tunable.

## Trusted commands are a different lane

`core/experiment_runner/runner.py::run_experiment` is for trusted,
lab-operator commands only (argv array, executable allowlist, no shell,
minimal credential-filtered env, rlimits, process-group timeout). Its
rlimits are a second layer, **not** isolation, and it must never be used to
execute untrusted repository code.

## Current limitation

The lab VM has no Docker CLI/daemon, so on this host every untrusted run
correctly returns `NOT_RUN`. Sandbox execution itself remains unverified
until run on a Docker host; the exact `docker run` argv is unit-tested via
`build_docker_command` (`tests/test_v3_sandbox.py`). Verify on a Docker host
before any E3/E4 evidence run that claims sandboxed execution.
