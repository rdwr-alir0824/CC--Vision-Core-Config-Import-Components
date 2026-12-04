# CCV Core installation guide

## Release boundary

This guide is prepared for the restricted release; final owner acceptance and
publication are pending. Application/image version is **1.0.0**, schema **1.0**.
The functional baseline is qualified v0.9.2 revision
`b63f07adc39ba6b70fab1eb7eb3792233ef15a4f`; the new release uses its own source
commit, image ID and offline packaging/runtime evidence.
See [release notes](RELEASE_NOTES.md) and [compatibility](API_MATRIX.md).

Preserve the existing qualified `ccv-core:0.9.2` image, runtime directory,
original Vision package and evidence. Build `ccv-core:1.0.0` separately using
[RELEASE_BUILD.md](RELEASE_BUILD.md); do not rename the old binary or repeat live
migration. Installation of the approved new image does not undo controller writes.
The final presentation-only source is proposed for owner CLI appearance review.
Do not execute the image build/export block until that review is approved.
The retained pre-UI source is `4229c44557aa51f5694d8d92d4e69f7088678faf`;
use the new source revision file, not that reference, for the future release image.

## Requirements

- Owner/vendor-approved appliance-local deployment and administrator access.
- Existing Linux x86_64 Docker Engine, local daemon access and Git.
- `stat`, `realpath`, Bash, sufficient approved storage and interactive terminal.
- Clean release source checkout and matching new core image with verified
  provenance and completed offline image validation.
- Protected incoming/runtime storage and approved artifact transfer.
- Trusted controller certificate chain for production operation.

Docker Compose, host Python, a utility server and additional appliance packages
are not required. The frozen installer does require Git; a new Git-free installer
is not included. Other versions/platforms are not certified by this guide.
No OS, Docker, vendor-container, network/firewall or certificate-store changes.

## Distribution contents and provenance

The publisher must provide:

1. Exact committed release source revision, obtainable through approved Git
   transfer; do not use a source-only archive lacking Git metadata with install.sh.
2. Newly built/offline-validated `ccv-core:1.0.0` image archive.
3. Current README/release guides included in the release commit.
4. Release manifest/checksums binding the source revision, actual image ID,
   revision/version/base-image labels, archive SHA-256 and exact supported scope.
5. Owner acceptance reference and known exclusions.

No new image archive or checksum is fabricated by workstation preparation. If exact image
revision/identity cannot be established, do not distribute it as qualified.
Retain destination image traceability or explicitly exclude that binary from
publication. Never ship operational packages, credential INIs or protected lab
reports as release examples.

Use the exact new-image build/export/provenance/checksum commands in
[RELEASE_BUILD.md](RELEASE_BUILD.md). Do not export vendor images, prune images,
replace old tags or claim the newly built image is the old qualified binary.

## Pinned release source and image installation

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
