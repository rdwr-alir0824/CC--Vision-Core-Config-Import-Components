# CCV Core v1.0.0 source, image and distribution procedure

Status: source preparation/focused checks complete; appliance build/export and
final owner approval pending. No release tag, push or GitHub publication is
performed by this procedure. Restricted scope/deferred scenarios remain in
[RELEASE_NOTES.md](RELEASE_NOTES.md).
The final source includes an approved-scope presentation-only CLI refinement.
Owner review of its actual appearance is still pending: **do not execute the
build/export block, push, tag or publish before appearance approval**.
Pre-UI revision `4229c44557aa51f5694d8d92d4e69f7088678faf` and its distribution
are preserved separately. Regenerated proposed source artifacts identify their
own local revision; owner acceptance does not retroactively qualify that binary.

## Source distribution

The workstation prepares a local release source commit and these files outside Git:

- `ccv-core-1.0.0-source.bundle`: exact committed source with Git history/metadata.
- `ccv-core-1.0.0-source.zip`: inspectable source snapshot, not a replacement for
  the installer's required Git checkout.
- `ccv-core-1.0.0-revision.txt`: exact source commit.
- `ccv-core-1.0.0-source.SHA256SUMS`: checksums of those three files.

The bundle is verified and cloned locally; its checkout must equal the release
commit. No operational exports, credentials, ignored legacy files, vendor PDFs,
bytecode, logs or Docker archives are added to the source commit/snapshot.
Transmit the files using approved SSH/WinSCP into protected incoming storage;
verify checksums against the owner-approved source manifest, not merely an
untrusted adjacent checksum file.

## Exact appliance build, offline validation and export commands

Execute only on the owner-approved CC 10.15.0.2 appliance, in a controlled Docker
packaging window. This builds a new image; it does not perform a controller API
operation, repeat live migration, reset configuration or overwrite the 0.9.2 image.
The original approved base image must still be locally available under the
Dockerfile's `python:3.13-slim` tag with the recorded baseline image ID. If it
is missing/different, stop for approved exact-base transfer; do not pull, retag
or silently substitute a newer base.

```bash
(
set -euo pipefail
umask 077
test "$(uname -s)" = Linux
test "$(uname -m)" = x86_64
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock

INCOMING=/opt/radware/storage/scripts/ccv-core-incoming
test "$(stat -c '%u:%g:%a' "$INCOMING")" = '0:0:700'
cd "$INCOMING"
sha256sum -c ccv-core-1.0.0-source.SHA256SUMS
RELEASE_REV="$(cat ccv-core-1.0.0-revision.txt)"
[[ "$RELEASE_REV" =~ ^[0-9a-f]{40}$ ]]
BASELINE=b63f07adc39ba6b70fab1eb7eb3792233ef15a4f
OLD_IMAGE=ccv-core:0.9.2
NEW_IMAGE=ccv-core:1.0.0

OLD_ID="$(docker image inspect "$OLD_IMAGE" --format '{{.Id}}')"
test "$(docker image inspect "$OLD_IMAGE" \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" \
  = "$BASELINE"
BASE_ID="$(docker image inspect "$OLD_IMAGE" \
  --format '{{index .Config.Labels "ccv.core.base-image"}}')"
test "$(docker image inspect python:3.13-slim --format '{{.Id}}')" = "$BASE_ID"
if docker image inspect "$NEW_IMAGE" >/dev/null 2>&1; then
  printf 'STOP: 1.0.0 image already exists; do not overwrite or rebuild it.\n'
  exit 1
fi

APP=/opt/radware/storage/scripts/ccv-core-v100-release
test ! -e "$APP"
git clone --no-checkout "$INCOMING/ccv-core-1.0.0-source.bundle" "$APP"
cd "$APP"
git checkout --detach "$RELEASE_REV"
test "$(git rev-parse HEAD)" = "$RELEASE_REV"
test -z "$(git status --porcelain)"
bash -n install.sh ccv-core.sh
OUT="/opt/radware/storage/scripts/ccv-core-v100-artifacts-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$OUT"

DOCKER_BUILDKIT=0 docker build \
  --pull=false --network none --target core \
  --label "org.opencontainers.image.version=1.0.0" \
  --label "org.opencontainers.image.revision=$RELEASE_REV" \
  --label "ccv.core.base-image=$BASE_ID" \
  --label "ccv.core.qualified-baseline=$BASELINE" \
  --tag "$NEW_IMAGE" . 2>&1 | tee "$OUT/build.log"

NEW_ID="$(docker image inspect "$NEW_IMAGE" --format '{{.Id}}')"
test "$(docker image inspect "$NEW_ID" \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" \
  = "$RELEASE_REV"
test "$(docker image inspect "$NEW_ID" \
  --format '{{index .Config.Labels "org.opencontainers.image.version"}}')" = '1.0.0'
test "$(docker image inspect "$NEW_ID" \
  --format '{{index .Config.Labels "ccv.core.base-image"}}')" = "$BASE_ID"
test "$(docker image inspect "$NEW_ID" \
  --format '{{.Os}} {{.Architecture}} {{.Config.User}} {{json .Config.Entrypoint}}')" \
  = 'linux amd64 10001:10001 ["python","-m","cc_vision_import.ccv"]'
docker image inspect "$NEW_ID" > "$OUT/ccv-core-1.0.0-provenance.json"

docker run --rm --pull=never --network none --read-only \
  --user 10001:10001 --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --entrypoint python "$NEW_ID" -B -c '
import ssl
from cc_vision_import.migration_cli import application_info
from cc_vision_import import migration_export, migration_assessment, migration_execution
from cc_vision_import.migration_package import SCHEMA_VERSION
assert all(module.APPLICATION_VERSION == "1.0.0" for module in (
    migration_export, migration_assessment, migration_execution))
assert SCHEMA_VERSION == "1.0"
context = ssl.create_default_context()
assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
application_info(print)
print("Offline release imports/version/schema/TLS initialization: PASS")
' 2>&1 | tee "$OUT/offline-runtime.log"

CCV_CORE_IMAGE="$NEW_IMAGE" \
CCV_CORE_DATA_DIR=/opt/radware/storage/scripts/ccv-runtime/core \
  ./ccv-core.sh --help 2>&1 | tee "$OUT/native-launcher-help.log"

test "$(docker image inspect "$NEW_IMAGE" --format '{{.Id}}')" = "$NEW_ID"
docker save -o "$OUT/ccv-core-1.0.0.tar" "$NEW_IMAGE"
test "$(docker image inspect "$NEW_IMAGE" --format '{{.Id}}')" = "$NEW_ID"
test "$(docker image inspect "$OLD_IMAGE" --format '{{.Id}}')" = "$OLD_ID"
test "$(docker image inspect python:3.13-slim --format '{{.Id}}')" = "$BASE_ID"
cd "$OUT"
sha256sum ccv-core-1.0.0.tar ccv-core-1.0.0-provenance.json \
  > ccv-core-1.0.0-image.SHA256SUMS
sha256sum -c ccv-core-1.0.0-image.SHA256SUMS
printf '\nRelease revision: %s\nNew image ID: %s\nPreserved old image ID: %s\nArtifacts: %s\n' \
  "$RELEASE_REV" "$NEW_ID" "$OLD_ID" "$OUT"
)
```

If image build or any verification fails, stop; retain sanitized local logs.
Do not repeat build over an existing 1.0.0 tag, weaken controls, silently change
the base, remove/prune images or repeat migration to compensate. Missing
destination baseline-image traceability is reported rather than assumed.
The native `--help` check uses the existing protected runtime mount read-only in
effect for help; it performs no API calls or qualification-package modification.
No `install.sh` provisioning or live menu operation is part of this build block.

## Distribution and GitHub draft

Before final publication the owner reviews the source revision/checksums, new
image ID/revision/base labels, archive SHA-256 and successful offline runtime/
native-launcher evidence. These are new-image packaging results, not a new live
migration pass. Preserve the old image and all historical checkpoint tags.

Proposed GitHub release title: **CCV Core v1.0.0 - restricted qualified scope**.
Use [RELEASE_NOTES.md](RELEASE_NOTES.md) as the release body, explicitly describing
inherited v0.9.2 live evidence, version/presentation-only changes and deferred scenarios.
Publish only approved source bundle/zip/revision/checksums and new image archive/
provenance/checksums. Keep build/runtime logs protected unless separately reviewed
for release; never attach migration packages, credentials or sensitive evidence.
Final source push, release tag and GitHub release creation require owner approval
and are not executed by this preparation.
