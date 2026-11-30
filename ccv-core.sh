#!/usr/bin/env bash

set -euo pipefail
umask 077

fail() {
    printf 'CCV Core: %s\n' "$*" >&2
    exit 1
}

# Standard startup uses operation-scoped live consent.
NETWORK_MODE="none"
LIVE_MODE=false
APP_ARGS=("$@")
PREPARE_FILE=""

case "$#" in
    0)
        NETWORK_MODE="bridge"
        LIVE_MODE=true
        APP_ARGS=(--interactive-live)
        ;;
    1)
        case "$1" in
            --help|-h)
                ;;
            --allow-live)
                NETWORK_MODE="bridge"
                LIVE_MODE=true
                ;;
            --offline)
                APP_ARGS=()
                ;;
            *)
                fail "Unsupported argument: $1"
                ;;
        esac
        ;;
    2)
        [[ "$1" == "--prepare-file" ]] \
            || fail "Unsupported arguments."

        PREPARE_FILE="$2"

        [[ -n "$PREPARE_FILE" ]] \
            || fail "JSON filename is required."
        ;;
    *)
        fail "Unsupported arguments."
        ;;
esac

APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"

cd -- "$APP_DIR"

command -v docker >/dev/null 2>&1 \
    || fail "Docker is not available."

# Use only the existing local appliance Docker daemon.
unset DOCKER_CONTEXT
export DOCKER_HOST="unix:///var/run/docker.sock"

[[ -S /var/run/docker.sock ]] \
    || fail "Standard local Docker socket is unavailable."

docker info >/dev/null 2>&1 \
    || fail "Cannot access the Docker daemon."

export CCV_CORE_IMAGE="${CCV_CORE_IMAGE:-ccv-core:0.7.0}"

DATA_DIR="${CCV_CORE_DATA_DIR:-../ccv-runtime/core}"

[[ -d "$DATA_DIR" ]] \
    || fail "Runtime data directory does not exist: $DATA_DIR"

DATA_DIR="$(cd -- "$DATA_DIR" && pwd -P)"

case "$DATA_DIR" in
    "$APP_DIR"|"$APP_DIR"/*)
        fail "Runtime data must be stored outside the application directory."
        ;;
esac

DATA_ATTRIBUTES="$(stat -c '%u:%g:%a' -- "$DATA_DIR")"

[[ "$DATA_ATTRIBUTES" == "10001:10001:700" ]] \
    || fail "Runtime directory requires ownership 10001:10001 and mode 700."

export CCV_CORE_DATA_DIR="$DATA_DIR"
# Permit explicit TLS exceptions in live mode unless
# the deployment administrator has disabled them.
TLS_EXCEPTION_DEFAULT=false

if [[ "$LIVE_MODE" == true ]]; then
    TLS_EXCEPTION_DEFAULT=true
fi

export CCV_ALLOW_INSECURE_TLS_EXCEPTION="${CCV_ALLOW_INSECURE_TLS_EXCEPTION:-$TLS_EXCEPTION_DEFAULT}"
# Custom CA files are supplied by the deployment administrator.
# Never modify the appliance certificate store.
if [[ "$LIVE_MODE" == true && -n "${CCV_TRUSTED_CA:-}" ]]; then
    fail "Use CCV_CORE_CA_FILE to specify a host CA file."
fi

export CCV_TRUSTED_CA=""
CA_FILE=""

if [[ "$LIVE_MODE" == true && -n "${CCV_CORE_CA_FILE:-}" ]]; then
    [[ "$CCV_CORE_CA_FILE" == /* ]] \
        || fail "Custom CA file requires an absolute path."

    [[ -f "$CCV_CORE_CA_FILE" ]] \
        || fail "Custom CA file does not exist."

    CA_FILE="$(realpath -e -- "$CCV_CORE_CA_FILE")" \
        || fail "Cannot resolve custom CA file."

    case "$CA_FILE" in
        "$APP_DIR"|"$APP_DIR"/*|"$DATA_DIR"|"$DATA_DIR"/*)
            fail "Custom CA must be outside the repository and writable data directory."
            ;;
        *','*|*'"'*|*$'\n'*|*$'\r'*)
            fail "Unsupported characters in custom CA path."
            ;;
    esac

    export CCV_TRUSTED_CA="/ccv-trusted-ca.pem"
fi

docker image inspect "$CCV_CORE_IMAGE" >/dev/null 2>&1 \
    || fail "Required image is not loaded: $CCV_CORE_IMAGE"

# Prevent ambiguous Docker bind-mount specifications.
case "$DATA_DIR" in
    *','*|*'"'*)
        fail "Unsupported characters in runtime directory path."
        ;;
esac

DOCKER_RUN=(
    docker run
    --rm
    --pull=never
    --read-only
    --user 10001:10001
    --cap-drop ALL
    --security-opt no-new-privileges:true
    --tmpfs /tmp:rw,noexec,nosuid,size=16m,mode=1777
    --workdir /data
    --mount "type=bind,source=$DATA_DIR,target=/data"
    --env CCV_ALLOW_INSECURE_TLS_EXCEPTION
    --env CCV_TRUSTED_CA
)

if [[ -n "$CA_FILE" ]]; then
    DOCKER_RUN+=(
        --mount "type=bind,source=$CA_FILE,target=/ccv-trusted-ca.pem,readonly"
    )
fi

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    exec "${DOCKER_RUN[@]}" --network none "$CCV_CORE_IMAGE" "$@"
fi

# Prepare only an explicitly selected file from protected
# incoming storage. Do not modify the uploaded original.
if [[ -n "$PREPARE_FILE" ]]; then
    [[ "$EUID" -eq 0 ]] \
        || fail "Authorized administrator required for file preparation."

    [[ ( "${PREPARE_FILE,,}" == *.json || "${PREPARE_FILE,,}" == *.ini ) ]] \
        || fail "A JSON or INI filename is required."

    [[ "$PREPARE_FILE" != */* &&
       "$PREPARE_FILE" != *\\* &&
       "$PREPARE_FILE" != .* &&
       "$PREPARE_FILE" != *[[:cntrl:]]* ]] \
        || fail "Use a filename, not a path."

    UPLOAD_PARENT="$(dirname "$APP_DIR")"
    INCOMING_DIR="$UPLOAD_PARENT/ccv-core-incoming"

    [[ -d "$UPLOAD_PARENT" && ! -L "$UPLOAD_PARENT" ]] \
        || fail "Incoming storage parent is unavailable."

    [[ "$(stat -c '%u' -- "$UPLOAD_PARENT")" == "0" ]] \
        || fail "Incoming storage parent must be root-owned."

    UPLOAD_PARENT_MODE="$(stat -c '%a' -- "$UPLOAD_PARENT")"

    (( (8#$UPLOAD_PARENT_MODE & 022) == 0 )) \
        || fail "Incoming storage parent must not be writable by group or others."

    [[ -d "$INCOMING_DIR" && ! -L "$INCOMING_DIR" ]] \
        || fail "Protected incoming directory is unavailable."

    [[ "$(stat -c '%u:%g:%a' -- "$INCOMING_DIR")" == "0:0:700" ]] \
        || fail "Incoming storage requires root:root and mode 700."

    SOURCE_FILE="$INCOMING_DIR/$PREPARE_FILE"

    [[ -f "$SOURCE_FILE" && ! -L "$SOURCE_FILE" ]] \
        || fail "Uploaded file is missing or is not a regular file."

    [[ "$(stat -c '%u:%h' -- "$SOURCE_FILE")" == "0:1" ]] \
        || fail "Uploaded file must be root-owned without additional hard links."

    SOURCE_MODE="$(stat -c '%a' -- "$SOURCE_FILE")"

    (( (8#$SOURCE_MODE & 022) == 0 )) \
        || fail "Uploaded file must not be writable by group or others."

    printf '[INFO] Preparing uploaded JSON file: %s\n' "$PREPARE_FILE"

    "${DOCKER_RUN[@]}" \
        --network none \
        -i \
        "$CCV_CORE_IMAGE" \
        "--prepare-file=$PREPARE_FILE" \
        < "$SOURCE_FILE" \
        || fail "JSON file preparation failed."

    printf '[ OK ] File available in CCV Core runtime storage.\n'
    printf '[INFO] Original uploaded file preserved.\n'
    exit 0
fi

[[ -t 0 && -t 1 ]] \
    || fail "An interactive terminal is required."

# Validate the supplied CA inside the restricted container.
if [[ -n "$CA_FILE" ]]; then
    printf '[INFO] Validating custom CA certificate bundle.\n'

    "${DOCKER_RUN[@]}" \
        --network none \
        --entrypoint python \
        "$CCV_CORE_IMAGE" \
        -c 'import ssl; ssl.create_default_context(cafile="/ccv-trusted-ca.pem")' \
        || fail "Custom CA validation failed. Check certificate format and container read permissions."

    printf '[ OK ] Custom CA certificate bundle loaded.\n'
fi

# Detect the existing host terminal setting without changing it.
export CCV_TERMINAL_ERASE=""

TTY_SETTINGS="$(LC_ALL=C stty -a 2>/dev/null || true)"

case "$TTY_SETTINGS" in
    *"erase = ^H;"*)
        export CCV_TERMINAL_ERASE="8"
        ;;
    *"erase = ^?;"*)
        export CCV_TERMINAL_ERASE="127"
        ;;
esac

DOCKER_RUN+=(--env CCV_TERMINAL_ERASE)

exec "${DOCKER_RUN[@]}" --network "$NETWORK_MODE" -it "$CCV_CORE_IMAGE" "${APP_ARGS[@]}"
