# Team installation

[Overview](../README.md) | [Operations](TEAM_OPERATIONS.md) |
[Release identity and limitations](TEAM_RELEASE_SCOPE.md)

Use the unchanged installer and launcher with the **published image**, not a new
build. The application checkout must be clean and pinned to
`2a7d0da9389311dec8d8934991cd8a6dcb14afb6`. Newer documentation belongs outside
that checkout. The installer compares Git HEAD with the image's revision label.

## Requirements and deployment choice

- Authorized administrative SSH access to a Linux x86_64 host.
- Compatible rootful Docker Engine on `/var/run/docker.sock`, without rootless
  or user-namespace ownership remapping. Bash, Git, `stat` and `realpath`.
- Git supporting partial clone and non-cone sparse checkout (Git 2.25 or newer);
  the focused local checkout validation used Git 2.56.1.windows.1.
- `sha256sum`; `unzip` preserving Unix permissions for team-kit extraction.
- Adequate protected storage for the image, packages, credentials and reports.
- Authorized controller accounts/permissions. Live sessions need approved HTTPS
  connectivity to management TCP 443 or the configured API port, DNS where
  hostnames are used, and trusted certificate authorities.

Do not open inbound container ports, mount the Docker socket into the container,
use privileged containers, disable firewalls or disable TLS verification.
Offline startup uses `--network none`; normal live startup uses Docker bridge.
Restrict live egress to authorized management APIs and necessary DNS.

Choose **one** root in an authorized Bash SSH session:

```bash
# A: appliance-local; a new dedicated path, not the existing installation.
ROOT=/opt/radware/storage/scripts/ccv-core-team-v1
```

```bash
# B: optional external utility server; proposed external-host path.
ROOT=/opt/ccv-core
```

The external model requires no CCV Core installation on either controller.
Ubuntu 22.04/24.04 LTS are candidate hosts, not qualified external platforms.
The installer has no Radware storage-prefix dependency, but its Linux, rootful
Docker, protected ownership and clean-Git requirements still apply.

## 1. Prepare a new installation root

Do not reuse or overwrite existing runtime directories, qualified images,
historical packages or an existing application checkout. Stop if the selected
root already exists; an administrator must choose a separate path.

```bash
set -euo pipefail
umask 077
test "$EUID" -eq 0
test "$(uname -s)" = Linux
test "$(uname -m)" = x86_64
test ! -e "$ROOT"
test ! -L "$ROOT"
mkdir -m 700 -- "$ROOT"
cd -- "$ROOT"
```

## 2. Obtain application files: choose one method

### GitHub-based minimal checkout

This materializes exactly 36 source/installation files while retaining clean,
shallow Git metadata. It was validated in a separate local directory, including
the installer file/Git gates, shell syntax and core help imports. Actual
Linux/Docker/storage preflight was not executed locally.

```bash
git clone --depth 1 --filter=blob:none --no-checkout --branch v1.0.0 \
  https://github.com/rdwr-alir0824/vision-cc-migrator.git "$ROOT/app"
git -C "$ROOT/app" config core.autocrlf false
git -C "$ROOT/app" config core.eol lf
git -C "$ROOT/app" sparse-checkout set --no-cone --stdin <<'CCV_CORE_FILES'
/.dockerignore
/.gitattributes
/Dockerfile
/ccv-core.sh
/install.sh
/src/cc_vision_import/__init__.py
/src/cc_vision_import/_contract_validation.py
/src/cc_vision_import/_json.py
/src/cc_vision_import/authentication.py
/src/cc_vision_import/backup_policy.py
/src/cc_vision_import/ccv.py
/src/cc_vision_import/client.py
/src/cc_vision_import/config.py
/src/cc_vision_import/contracts.py
/src/cc_vision_import/credential_cli.py
/src/cc_vision_import/credentials.py
/src/cc_vision_import/files.py
/src/cc_vision_import/http_backend.py
/src/cc_vision_import/ldap_permissions.py
/src/cc_vision_import/migration_assessment.py
/src/cc_vision_import/migration_cli.py
/src/cc_vision_import/migration_execution.py
/src/cc_vision_import/migration_export.py
/src/cc_vision_import/migration_manifest.py
/src/cc_vision_import/migration_package.py
/src/cc_vision_import/objects.py
/src/cc_vision_import/presentation.py
/src/cc_vision_import/scheduler.py
/src/cc_vision_import/scheduler_cli.py
/src/cc_vision_import/scheduler_compatibility.py
/src/cc_vision_import/scheduler_policies.py
/src/cc_vision_import/scheduler_reconciliation.py
/src/cc_vision_import/scheduler_references.py
/src/cc_vision_import/scheduler_schema.py
/src/cc_vision_import/tls_policy.py
/src/cc_vision_import/transport.py
CCV_CORE_FILES
git -C "$ROOT/app" checkout --detach 2a7d0da9389311dec8d8934991cd8a6dcb14afb6
```

Git may emit an annotated-tag clone warning; the command's successful exit and
the explicit tag/HEAD checks below establish identity. Stop on command failure.
If the host cannot support sparse checkout, use a **full pinned checkout** in a
new dedicated root instead; never manually delete tracked files to imitate it:

```bash
# Alternative to the entire minimal-checkout block; app must not exist.
git clone --depth 1 --no-checkout --branch v1.0.0 \
  https://github.com/rdwr-alir0824/vision-cc-migrator.git "$ROOT/app"
git -C "$ROOT/app" config core.autocrlf false
git -C "$ROOT/app" config core.eol lf
git -C "$ROOT/app" checkout --detach 2a7d0da9389311dec8d8934991cd8a6dcb14afb6
```

The full checkout exposes historical documentation. Review its audience and
confidentiality constraints; it is not the recommended team payload.

### Offline supplementary team kit

The separately named kit is pending owner publication approval. Once approved,
obtain `ccv-core-1.0.0-team-kit.zip`, its metadata JSON and independent SHA-256
manifest through an approved internal channel. The owner has confirmed that
intended recipients may access the existing repository history and original
release assets; no broader/public distribution is approved.
Unlike a raw extracted source ZIP, this kit includes the Git metadata required
by the existing installer. No original source bundle upload is required.

Set `STAGING` to an existing protected download directory containing those three
files. Verify the manifest against the independently approved publication record
before trusting it:

```bash
STAGING=/root/ccv-core-downloads
cd -- "$STAGING"
sha256sum -c ccv-core-1.0.0-team-kit.SHA256SUMS
unzip -q ccv-core-1.0.0-team-kit.zip -d "$ROOT"
```

The kit has 36 application/support files plus four operator guides outside `app/`,
and necessary shallow/partial Git metadata. Do not expand the sparse checkout
offline: omitted blobs are intentionally absent and may require GitHub access.

### Verify either checkout

```bash
SOURCE_REVISION=2a7d0da9389311dec8d8934991cd8a6dcb14afb6
test "$(git -C "$ROOT/app" rev-parse HEAD)" = "$SOURCE_REVISION"
test "$(git -C "$ROOT/app" rev-parse 'v1.0.0^{commit}')" = "$SOURCE_REVISION"
test -z "$(git -C "$ROOT/app" status --porcelain)"
test -f "$ROOT/app/Dockerfile"
test -x "$ROOT/app/ccv-core.sh"
```

Do not copy current guides into `app/`, update its HEAD, or use a dirty checkout.
Compose, historical entrypoints, tests and engineering trackers are not needed
for this launcher workflow; they remain in the maintenance repository.

## 3. Obtain and verify the approved image

From the [official v1.0.0 release](https://github.com/rdwr-alir0824/vision-cc-migrator/releases/tag/v1.0.0),
download only these four existing assets for installation:

- `ccv-core-1.0.0.tar`
- `ccv-core-1.0.0-provenance.json`
- `ccv-core-1.0.0-revision.txt`
- `ccv-core-1.0.0-image.SHA256SUMS`

Create `$ROOT/distribution` root-owned/mode 700 and transfer these files into it
using an approved protected channel. No migration data belongs in distribution.
Checksum verification does not independently establish publisher authenticity.

```bash
mkdir -m 700 -- "$ROOT/distribution"
```

After transferring the four files:

```bash
cd -- "$ROOT/distribution"
sha256sum -c ccv-core-1.0.0-image.SHA256SUMS
printf '%s\n' \
  '76f31d260e23f9e85ab3fd85c46fd53ebaf447a0d5020d335d2551f6c284c059  ccv-core-1.0.0.tar' \
  'ac0a33d74f2125fd435c9efd269b2bf77dc08e84be9110a7df41bb8fc02f57de  ccv-core-1.0.0-provenance.json' \
  '4304508c506cfb3dc3d6b2cb9a88d8d0f60c5534dea8b01733c27728d2248b12  ccv-core-1.0.0-revision.txt' \
  | sha256sum -c -
test "$(cat ccv-core-1.0.0-revision.txt)" = "$SOURCE_REVISION"

unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock
docker info >/dev/null
EXPECTED_IMAGE_ID=sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e
existing_id="$(docker image ls --quiet --no-trunc --filter reference=ccv-core:1.0.0)"
case "$existing_id" in
  "") docker load -i ccv-core-1.0.0.tar ;;
  "$EXPECTED_IMAGE_ID") printf '%s\n' 'Approved image already loaded; preserving it.' ;;
  *) printf '%s\n' 'STOP: existing v1.0.0 image differs; do not replace or retag it.' >&2; exit 1 ;;
esac
test "$(docker image inspect ccv-core:1.0.0 --format '{{.Id}}')" = "$EXPECTED_IMAGE_ID"
test "$(docker image inspect ccv-core:1.0.0 --format '{{index .Config.Labels "org.opencontainers.image.version"}}')" = 1.0.0
test "$(docker image inspect ccv-core:1.0.0 --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" = "$SOURCE_REVISION"
test "$(docker image inspect ccv-core:1.0.0 --format '{{index .Config.Labels "ccv.core.base-image"}}')" = sha256:1027b00b5e347f838a953a6788820eaa24d51a61a13570020011bb85b86ae598
test "$(docker image inspect ccv-core:1.0.0 --format '{{.Os}} {{.Architecture}} {{.Config.User}} {{json .Config.Entrypoint}}')" = 'linux amd64 10001:10001 ["python","-m","cc_vision_import.ccv"]'
```

Keep `ccv-core:0.9.2` and all other qualified images unchanged. Do not use
`--allow-pull`, run `docker build`, prune images, or retag during this installation.
The base-image check verifies the recorded label, not reconstructed ancestry.

## 4. Protected storage, preflight and startup

The custom data directory must preexist. Incoming is the fixed sibling
`ccv-core-incoming`, not a configurable `incoming/` alias.

```bash
mkdir -m 700 -- "$ROOT/runtime"
mkdir -m 700 -- "$ROOT/runtime/core"
chown 10001:10001 -- "$ROOT/runtime/core"
mkdir -m 700 -- "$ROOT/ccv-core-incoming"
test "$(stat -c '%u:%g:%a' "$ROOT")" = 0:0:700
test "$(stat -c '%u:%g:%a' "$ROOT/runtime/core")" = 10001:10001:700
test "$(stat -c '%u:%g:%a' "$ROOT/ccv-core-incoming")" = 0:0:700
export CCV_CORE_DATA_DIR="$ROOT/runtime/core"
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
cd -- "$ROOT/app"
test "$(docker image inspect ccv-core:1.0.0 --format '{{.Id}}')" = "$EXPECTED_IMAGE_ID"
./install.sh --check
# Only after preflight passes and the same approved image remains loaded:
./install.sh
./ccv-core.sh --offline
```

Select **12** to inspect application information (version 1.0.0/schema 1.0), then
**0** for normal exit. The installer performs its existing isolated storage and
launcher smoke checks. It must use the loaded matching image; if it is removed
between these steps, stop rather than allow its source-build fallback.

For an authorized live session:

```bash
cd -- "$ROOT/app"
export CCV_CORE_DATA_DIR="$ROOT/runtime/core"
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
./ccv-core.sh
```

Use hidden password entry and operation-scoped consent. If a private CA is
required, supply an approved readable PEM bundle outside `app/` and the writable
data directory through `CCV_CORE_CA_FILE`. Do not set host `CCV_TRUSTED_CA`.
See [operations](TEAM_OPERATIONS.md). No new external qualification pass is
claimed by these instructions.

## 5. Isolated read-only preflight on an existing appliance

The owner separately authorized isolated staging and `./install.sh --check` on
the available Cyber Controller 10.15.0.2, through an existing administrative SSH
session. The workstation cannot reach that host directly, so execution and its
result remain pending owner-supplied evidence.

The block below stages the same exact 36-file application selection from GitHub,
using the frozen Dockerfile to generate its core COPY list. It does not install,
build, load, launch a container or contact management APIs. The new protected
directories and log belong only to the isolated staging root. Existing images,
installation, runtime directories and migration data are untouched.

```bash
(
set -euo pipefail
umask 077
trap 'printf "STOP: isolated preflight preparation failed at line %s.\n" "$LINENO" >&2' ERR
test "$EUID" -eq 0
test "$(uname -s)" = Linux
test "$(uname -m)" = x86_64
for tool in git docker stat realpath mktemp awk wc sort tee sha256sum date; do
  command -v "$tool" >/dev/null || {
    printf 'STOP: required command unavailable: %s\n' "$tool" >&2
    exit 1
  }
done
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock
REV=2a7d0da9389311dec8d8934991cd8a6dcb14afb6
IMAGE=ccv-core:1.0.0
EXPECTED=sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e
docker info >/dev/null
test "$(docker image inspect "$IMAGE" --format '{{.Id}}')" = "$EXPECTED"
test "$(docker image inspect "$IMAGE" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" = "$REV"
IMAGES_BEFORE="$(docker image ls --no-trunc --format '{{.ID}} {{.Repository}}:{{.Tag}}' | sort)"

ROOT="$(mktemp -d /opt/radware/storage/scripts/ccv-core-preflight-XXXXXXXX)"
chown 0:0 -- "$ROOT"
LOG="$ROOT/installer-preflight-$(date -u +%Y%m%dT%H%M%SZ).log"
printf 'Isolated staging: %s\n' "$ROOT"
export GIT_TERMINAL_PROMPT=0
git clone --depth 1 --filter=blob:none --no-checkout --branch v1.0.0 \
  https://github.com/rdwr-alir0824/vision-cc-migrator.git "$ROOT/app"
git -C "$ROOT/app" config core.autocrlf false
git -C "$ROOT/app" config core.eol lf
{
  printf '%s\n' '/.dockerignore' '/.gitattributes' '/Dockerfile' '/ccv-core.sh' '/install.sh'
  git -C "$ROOT/app" show HEAD:Dockerfile |
    awk '{for (i=1; i<=NF; i++) if ($i ~ /^src\/cc_vision_import\/[A-Za-z0-9_]+\.py$/) print "/" $i}'
} > "$ROOT/sparse-paths"
test "$(wc -l < "$ROOT/sparse-paths")" -eq 36
git -C "$ROOT/app" sparse-checkout set --no-cone --stdin < "$ROOT/sparse-paths"
git -C "$ROOT/app" checkout --detach "$REV"
test "$(git -C "$ROOT/app" rev-parse HEAD)" = "$REV"
test "$(git -C "$ROOT/app" rev-parse 'v1.0.0^{commit}')" = "$REV"
test -z "$(git -C "$ROOT/app" status --porcelain)"
test -x "$ROOT/app/install.sh"
test -x "$ROOT/app/ccv-core.sh"

mkdir -m 700 -- "$ROOT/runtime"
mkdir -m 700 -- "$ROOT/runtime/core" "$ROOT/ccv-core-incoming"
chown 10001:10001 -- "$ROOT/runtime/core"
test "$(stat -c '%u:%g:%a' "$ROOT")" = 0:0:700
test "$(stat -c '%u:%g:%a' "$ROOT/runtime/core")" = 10001:10001:700
test "$(stat -c '%u:%g:%a' "$ROOT/ccv-core-incoming")" = 0:0:700
export CCV_CORE_DATA_DIR="$ROOT/runtime/core"
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
cd -- "$ROOT/app"
trap - ERR
START=$SECONDS
set +e
./install.sh --check 2>&1 | tee "$LOG"
STATUS=("${PIPESTATUS[@]}")
set -e
printf 'Installer exit code: %s\nDuration seconds: %s\nLog: %s\n' \
  "${STATUS[0]}" "$((SECONDS-START))" "$LOG"
if [[ "${STATUS[1]}" -ne 0 ]]; then
  printf '%s\n' 'ERROR: preflight log capture failed.' >&2
  exit "${STATUS[1]}"
fi
IMAGES_AFTER="$(docker image ls --no-trunc --format '{{.ID}} {{.Repository}}:{{.Tag}}' | sort)"
if [[ "$IMAGES_BEFORE" != "$IMAGES_AFTER" ]]; then
  printf '%s\n' 'ERROR: image inventory changed; investigate before qualification.' >&2
  exit 1
fi
test "$(docker image inspect "$IMAGE" --format '{{.Id}}')" = "$EXPECTED"
test -z "$(git status --porcelain)"
sha256sum "$LOG"
exit "${STATUS[0]}"
)
```

Expected success is installer exit 0 and `[ OK ] Read-only preflight completed`,
with unchanged image inventory. Preserve the isolated log and report its output,
exit code and SHA-256. Do not run the full installer or launcher afterwards under
this authorization. This is a checkout/installer preflight, not a Linux ZIP
extraction pass, external connectivity qualification or migration regression.
Any preparation/preflight failure is a result to investigate, not permission
to rebuild, reload an image, upgrade host tools or alter the existing instance.
