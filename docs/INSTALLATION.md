# CCV Core installation guide

## Release boundary

The restricted release is owner-approved and
[published](https://github.com/rdwr-alir0824/vision-cc-migrator/releases/tag/v1.0.0).
Application/image version is **1.0.0**, schema **1.0**.
The functional baseline is qualified v0.9.2 revision
`b63f07adc39ba6b70fab1eb7eb3792233ef15a4f`; the new release uses its own source
commit, image ID and offline packaging/runtime evidence.
See [release notes](RELEASE_NOTES.md) and [compatibility](API_MATRIX.md).

Preserve the existing qualified `ccv-core:0.9.2` image, runtime directory,
original Vision package and evidence. Reuse the built `ccv-core:1.0.0` image:
revision `2a7d0da9389311dec8d8934991cd8a6dcb14afb6`, image ID
`sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e`.
The owner reports CC 10.15.0.2 installation, isolated runtime validation and SSH
menu rendering passed. No external-host installation/live connectivity is
qualified. Do not rebuild, retag the old binary or repeat migration.
Installation does not undo controller writes. New documentation revisions do
not replace the image build revision. Existing appliance-local instructions
below remain available; the optional external procedure follows separately.

## Requirements

- Owner-approved host and administrator access; vendor approval for appliance-local deployment.
- Existing Linux x86_64 Docker Engine, local daemon access and Git.
- `stat`, `realpath`, Bash, sufficient approved storage and interactive terminal.
- Clean release source checkout and matching new core image with verified
  provenance and completed offline image validation.
- Protected incoming/runtime storage and approved artifact transfer.
- Trusted controller certificate chain for production operation.

Docker Compose and host Python are not required. A utility server is optional,
not mandatory. The frozen installer does require Git; a new Git-free installer
is not included. Other versions/platforms are not certified by this guide.
Do not modify appliance OS, Docker, vendor containers or certificate stores.
For an external host, have administrators provision approved Docker/network/CA
prerequisites beforehand; do not disable firewalls or TLS.

## Distribution contents and provenance

The publisher must provide:

1. Exact committed release source revision, obtainable through approved Git
   transfer; do not use a source-only archive lacking Git metadata with install.sh.
2. Newly built/offline-validated `ccv-core:1.0.0` image archive.
3. Current README/release guides, delivered separately if newer than the built source.
4. Release manifest/checksums binding the source revision, actual image ID,
   revision/version/base-image labels, archive SHA-256 and exact supported scope.
5. Owner acceptance reference and known exclusions.

No new image archive or checksum is fabricated by workstation preparation. If exact image
revision/identity cannot be established, do not distribute it as qualified.
Retain destination image traceability or explicitly exclude that binary from
publication. Never ship operational packages, credential INIs or protected lab
reports as release examples.

The earlier build/export/provenance/checksum procedure is retained in
[RELEASE_BUILD.md](RELEASE_BUILD.md) as preparation history. The image now exists:
reuse the exact verified distribution; do not rerun its build for this update.
Do not export vendor images, prune images, replace old tags or claim the 1.0.0
image is the old qualified binary.

## Option A - Appliance-local deployment

### Pinned release source and image installation

For an approved deployment, transfer the source Git bundle, release-revision
file and approved source checksum manifest into protected incoming storage.
Verify checksums through a trusted publisher channel. Prepare a dedicated
directory under approved appliance storage; do not replace the old checkout.

```bash
set -euo pipefail
umask 077
INCOMING=/opt/radware/storage/scripts/ccv-core-incoming
cd "$INCOMING"
sha256sum -c ccv-core-1.0.0-source.SHA256SUMS
RELEASE_REV="$(cat ccv-core-1.0.0-revision.txt)"
APP=/opt/radware/storage/scripts/ccv-core-v100
test ! -e "$APP"
git clone --no-checkout "$INCOMING/ccv-core-1.0.0-source.bundle" "$APP"
cd "$APP"
git checkout --detach "$RELEASE_REV"
test "$(git rev-parse HEAD)" = "$RELEASE_REV"
test -z "$(git status --porcelain)"
```

Do not pull develop or edit the release checkout before running the installer:
it compares the image revision against Git HEAD. Later documentation updates may
be delivered separately; they are not a reason to rebuild the release image.

Use the matching release image when already present. If absent, verify the supplied archive
SHA-256 against the approved publisher manifest through a trusted channel before
an authorized `docker load -i ccv-core-1.0.0.tar`.
Do not load over an existing image tag or replace an image with a different ID
without a separate deployment decision. A checksum alone is not authenticity.

Before installation, require the release image to be present:

```bash
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock
docker image inspect ccv-core:1.0.0 \
  --format '{{.Id}} {{.Os}} {{.Architecture}} {{.Config.User}} {{json .Config.Entrypoint}}'
test "$(docker image inspect ccv-core:1.0.0 \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" \
  = "$RELEASE_REV"
test "$(docker image inspect ccv-core:1.0.0 \
  --format '{{index .Config.Labels "org.opencontainers.image.version"}}')" = '1.0.0'
./install.sh --check
```

Compare image ID to the approved manifest; expected platform/configuration are
Linux/amd64, user 10001:10001 and entrypoint
`["python","-m","cc_vision_import.ccv"]`.
On any mismatch stop; do not rebuild, retag or use `--allow-pull` as a workaround.
The deployment procedure supplies a prebuilt image, so no base-image pull/build is
needed. Initial separately authorized provisioning may then use `./install.sh`
with that verified image present. Do not rerun the old 0.9.2 installer or overwrite
its image. A separate new-image installation is not live migration qualification.

## Storage and runtime

Default directories:

| Path relative to scripts/ | Ownership/mode | Purpose |
|---|---|---|
| `ccv-core/` | Administrator-controlled clean Git checkout | Application/launcher |
| `ccv-core-incoming/` | root:root, 700 | Protected uploads |
| `ccv-runtime/core/` | 10001:10001, 700 | Runtime files, exports and reports |

Prepared files use 10001:10001 and mode 600. The installer validates dedicated
storage; do not broaden permissions or modify vendor directories to bypass it.
Use approved `CCV_CORE_DATA_DIR` only with existing compatible protected storage.
Customer data must remain outside the source checkout and image.

Launch with `./ccv-core.sh --offline` for local inspection/credential preparation
or `./ccv-core.sh` for separately authorized live operations. Menu 12 is
information; menu 13 exits. See [OPERATIONS.md](OPERATIONS.md).
For a supplied trusted CA, use `CCV_CORE_CA_FILE` outside repository/runtime
storage and `CCV_ALLOW_INSECURE_TLS_EXCEPTION=false`; no certificate-store edits.
Unverified lab exceptions are not a production trust substitute.

## Updates, rollback and troubleshooting

- Do not update or rebuild merely because documentation HEAD changed.
- Release update/image selection requires explicit deployment approval and
  matching pinned source/image provenance. Preserve old images and data.
- Selecting a previously qualified application image is application rollback
  only; it does not reverse controller writes.
- Missing/wrong image, dirty checkout, permission failure, invalid CA or unsupported
  ownership mapping: stop and report the actual preflight error. Do not weaken
  TLS, capabilities or storage protection, or modify the appliance OS.
- Uncertain configuration outcomes follow the [operating recovery procedure](OPERATIONS.md#failure-and-uncertain-write-disposition).

## Option B: External utility server

Status: owner-approved optional architecture, **not externally qualified**.
The example is checked against the existing scripts/configuration, not executed
on an external host. Ubuntu 22.04/24.04 LTS are candidates, not certified hosts.
No application/installer change is required for the paths below.

### Security and network prerequisites

- Dedicated Linux x86_64 server/VM, compatible existing Docker Engine, Git, Bash,
  `stat`, `realpath`, `sha256sum`, sufficient storage for packages/reports/backups.
- Root-controlled administration over restricted SSH. Docker-daemon access is
  privileged host access. The current installer uses the local rootful daemon
  at `/var/run/docker.sock`; rootless/user-namespace remapping is rejected and
  would require separate qualification, not disabling security controls.
- Approved routing and container bridge egress to both management interfaces,
  HTTPS TCP 443 or their configured API ports, and DNS where hostnames are used.
  Supply a management hostname or `https://hostname:port` in connection prompts.
  Do not use loopback addresses to refer to remote appliances.
- Trusted CA chains and correct endpoint hostname certificates; appropriate
  controller accounts/permissions, entered through hidden password prompts.
- Protected persistent storage and approved retention/backup arrangements.
  Allow only necessary API/DNS egress; no inbound application ports, privileged
  containers or container Docker-socket mount. Do not disable host firewalls/TLS.
  Separately allow host GitHub HTTPS or approved Git transport if fetching source.

### Actual installer/launcher compatibility

| Implementation | Supported setting / constraint |
|---|---|
| `install.sh` | No hardcoded Radware storage prefix; derives paths from its own directory. Requires a clean Git checkout whose HEAD equals image revision; image fixed to `ccv-core:1.0.0`. Missing image can trigger a build: this procedure requires the verified image first. |
| Runtime | Both scripts accept `CCV_CORE_DATA_DIR`; custom directory must already exist, outside app, UID/GID 10001:10001, mode 700. |
| Incoming | Fixed sibling `<parent-of-app>/ccv-core-incoming`; no incoming-directory environment override. Root:root 700; prepared source file root-owned, regular, non-symlink, one hard link, not group/other writable. |
| Launcher image/TLS | `CCV_CORE_IMAGE`, `CCV_CORE_CA_FILE` and `CCV_ALLOW_INSECURE_TLS_EXCEPTION` supported. Do not set host `CCV_TRUSTED_CA` for live startup: launcher sets the container CA path itself. |
| Dockerfile | Core is Linux image code plus `/data` workdir; no appliance-only runtime path or service dependency. Runtime UID/GID 10001:10001. |
| Compose core | Supports image/data settings; network mode fixed to none, so offline only as supplied. No CA bind in supplied core service. Use native launcher for live mode; do not use historical source/destination experimental services as substitutes. |

Use the proposed layout with **one required naming adjustment**:

```text
/opt/ccv-core/                    root:root 700
  app/                          clean Git checkout at built revision
  runtime/core/                 10001:10001 700, mounted at /data
  ccv-core-incoming/             root:root 700 (not incoming/)
  distribution/                 root:root 700, image archive/manifests
```

Literal `/opt/ccv-core/incoming/` is not configurable through the existing
installer/launcher. Do not use a symlink (incoming checks reject it). Supporting
that exact name would require a separately approved script change; none is made.
The default runtime would be `/opt/ccv-core/ccv-runtime/core`; the supported
override below selects `/opt/ccv-core/runtime/core` without changing defaults.

### 1. Prepare a new host directory and pinned source

Run on the separately approved external host as root, not on an appliance.
This intentionally stops if `/opt/ccv-core` exists; inspect/reconcile an existing
installation rather than overwriting it. These are instructions, not executed
external qualification. No source bundle/WinSCP source upload is required.

```bash
(
set -euo pipefail
umask 077
test "$(id -u)" = 0
test "$(uname -s)" = Linux
test "$(uname -m)" = x86_64
test ! -e /opt/ccv-core
test ! -L /opt/ccv-core
mkdir -m 700 /opt/ccv-core
cd /opt/ccv-core
mkdir -m 700 runtime ccv-core-incoming distribution
mkdir -m 700 runtime/core
chown 10001:10001 runtime/core
git clone --no-checkout --single-branch --branch develop/ccv-core \
  https://github.com/rdwr-alir0824/CC--Vision-Core-Config-Import-Components.git app
cd app
git fetch origin refs/heads/develop/ccv-core:refs/remotes/origin/develop/ccv-core
git checkout --detach 2a7d0da9389311dec8d8934991cd8a6dcb14afb6
test "$(git rev-parse HEAD)" = 2a7d0da9389311dec8d8934991cd8a6dcb14afb6
test -z "$(git status --porcelain)"
)
```

Keep newer guides outside `app/` or read them from the documentation repository.
Do not check out documentation HEAD in the deployment directory.

### 2. Transfer, verify and load the existing image

Using approved SSH/SFTP, place the existing distributed
`ccv-core-1.0.0.tar`, `ccv-core-1.0.0-provenance.json`,
`ccv-core-1.0.0-revision.txt` and `ccv-core-1.0.0-image.SHA256SUMS`
in `/opt/ccv-core/distribution/` as root-owned mode-600 regular files.
If the approved manifest lists different evidence filenames, transfer those
exact files too. Obtain the expected archive SHA-256/manifest through a trusted
owner channel. An adjacent untrusted manifest or the image ID alone is not an
archive checksum/authenticity check. The verified archive SHA-256 is
`76f31d260e23f9e85ab3fd85c46fd53ebaf447a0d5020d335d2551f6c284c059`;
see [distribution evidence](RELEASE_DISTRIBUTION.md) for the other file hashes.
Never substitute the image ID as the archive checksum.

After confirming the manifest is the approved one:

```bash
(
set -euo pipefail
umask 077
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock
cd /opt/ccv-core/distribution
sha256sum -c ccv-core-1.0.0-image.SHA256SUMS
EXPECTED=sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e
if docker image inspect ccv-core:1.0.0 >/dev/null 2>&1; then
  test "$(docker image inspect ccv-core:1.0.0 --format '{{.Id}}')" = "$EXPECTED"
else
  docker load -i ccv-core-1.0.0.tar
fi
test "$(docker image inspect ccv-core:1.0.0 --format '{{.Id}}')" = "$EXPECTED"
test "$(docker image inspect ccv-core:1.0.0 \
  --format '{{index .Config.Labels "org.opencontainers.image.version"}}')" = 1.0.0
test "$(docker image inspect ccv-core:1.0.0 \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" \
  = 2a7d0da9389311dec8d8934991cd8a6dcb14afb6
test "$(docker image inspect ccv-core:1.0.0 \
  --format '{{.Os}} {{.Architecture}} {{.Config.User}} {{json .Config.Entrypoint}}')" \
  = 'linux amd64 10001:10001 ["python","-m","cc_vision_import.ccv"]'
cd /opt/ccv-core/app
export CCV_CORE_DATA_DIR=/opt/ccv-core/runtime/core
./install.sh --check
# Verified image is already present: installer reuses it, without a build/pull.
./install.sh
)
```

Stop on mismatch; do not retag, rebuild, replace an existing different image or
use `--allow-pull`. The installer performs an isolated network-none smoke check
(including a temporary data write removed on close) and launcher help. It does
not certify external API connectivity or migration compatibility.

### 3. Start offline or live using the existing launcher

Run each launch from an actual SSH TTY, not through an output pipe.

```bash
cd /opt/ccv-core/app
export CCV_CORE_IMAGE=ccv-core:1.0.0
export CCV_CORE_DATA_DIR=/opt/ccv-core/runtime/core
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
./ccv-core.sh --offline
```

Offline uses network none. Menu 12 should show application 1.0.0/schema 1.0;
13 exits. This external-host check remains pending actual execution.

For a separately authorized live operation, retain those environment settings:

```bash
./ccv-core.sh
```

No-argument launch uses bridge networking and `--interactive-live`; it retains
per-operation live consent and all import authorizations. Do not substitute
`--allow-live`, which bypasses the initial interactive live-consent gate.
If the controller CA is not in the image trust bundle, set
`CCV_CORE_CA_FILE` to the actual approved absolute PEM file outside app/runtime
before live launch. Its file permissions must permit UID 10001 to read the
read-only mount. A root-only parent directory can protect host custody.
No CA keys or credentials belong in that bundle. Do not modify the image or
certificate stores to make this example work.

See [external operating instructions](OPERATIONS.md#external-utility-server-workflow)
for file custody, backup, transfer and separate destination approvals.
