# Team operations and troubleshooting

[Overview](../README.md) | [Installation](TEAM_INSTALLATION.md) |
[Release scope](TEAM_RELEASE_SCOPE.md)

Use the installed `app/ccv-core.sh`, not `master.py`, `ccv.sh`, a bare
`python -m cc_vision_import`, or historical Compose services.

## Session startup

Choose the root used during installation:

```bash
# Appliance-local:
ROOT=/opt/radware/storage/scripts/ccv-core-team-v1
```

```bash
# Optional external host:
ROOT=/opt/ccv-core
```

```bash
set -euo pipefail
umask 077
cd -- "$ROOT/app"
export CCV_CORE_DATA_DIR="$ROOT/runtime/core"
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
./ccv-core.sh --offline
```

Offline mode isolates networking. Select **12** for application information,
**11** for package inspection, **3** for offline credential preparation, or
**0** to exit. Native host Python and Compose are not required to operate the image.

For explicitly authorized management API access, start `./ccv-core.sh` without
arguments in an actual SSH TTY. Do not use `--allow-live` to bypass initial consent.
For a private CA, configure an approved readable PEM file outside `app/` and
`runtime/core/`:

```bash
export CCV_CORE_CA_FILE=/approved/certificates/controller-ca.pem
./ccv-core.sh
```

Replace the example certificate path with the approved file. The launcher mounts
it read-only and validates it in an isolated container. Do not disable certificate
verification, modify the host trust store, or set host `CCV_TRUSTED_CA`.

## Migration workflow

1. **Export**: connect to the authorized source and use integrated export
   (menu **8**). Choose product and Physical/Organization scope explicitly.
   Preserve the original package and its checksum.
2. **Prepare credentials offline**: use menu **3**, select the actual input and
   create a separate prepared output. Packages may contain plaintext credentials.
3. **Inspect**: use menu **11**; resolve integrity/mapping problems before live use.
4. **Assess**: connect to the authorized destination and use menu **9**.
   Read-only compatibility assessment is not permission to import.
5. **Execute**: use menu **10** only after explicit approval of the chosen
   package, destination, scope and Scheduler candidates.
6. **Verify**: preserve the execution report, resolve BLOCKED/UNRESOLVED/PARTIAL
   results, and independently check actual destination behavior where required.
   HTTP acceptance alone does not prove an asynchronous job completed.

Appliance-local: perform source export on the source host, securely transfer the
protected package to the destination host when necessary, then assess/import
there. External: when both APIs are reachable, the package can stay on the utility
server throughout; neither controller requires a local CCV Core installation.

The UI provides cancellation and return-to-menu instructions. Never force
unknown mappings, broaden LDAP permissions, reuse foreign controller device IDs,
overwrite outputs, or treat an incomplete result as success.

## Incoming files and backups

Keep all operational data outside `app/` and outside Git. The protected incoming
directory is `$ROOT/ccv-core-incoming`, root:root/mode 700. Runtime data is
`$ROOT/runtime/core`, 10001:10001/mode 700.

Transfer an explicitly selected JSON or INI file into incoming using an approved
encrypted channel. Do not overwrite an existing file. As authorized administrator,
prepare a controlled runtime copy using a basename, not a path:

```bash
# Illustrative filename only; substitute the actual approved uploaded file.
test -f "$ROOT/ccv-core-incoming/migration-input.json"
test ! -L "$ROOT/ccv-core-incoming/migration-input.json"
chown 0:0 -- "$ROOT/ccv-core-incoming/migration-input.json"
chmod 600 -- "$ROOT/ccv-core-incoming/migration-input.json"
cd -- "$ROOT/app"
./ccv-core.sh --prepare-file migration-input.json
```

The launcher validates source ownership/links, uses network isolation, preserves
the uploaded original and refuses an output collision. It is not an import
command. Use the interactive workflow to select and inspect the prepared file.

- Back up runtime data and reports while no CCV Core process is writing them.
- Use separately approved protected backup storage outside application/runtime;
  preserve numeric ownership and file permissions, record SHA-256 checksums,
  and restrict access to both originals and backups.
- Backups are not automatically encrypted. Apply the team's approved encryption,
  retention and secure-transfer controls; do not attach them to releases/issues.
- Never place credentials in shell arguments, source-control profiles or logs.
- Do not bulk-change runtime ownership, prune backups, or restore over live data.
  Restoration and uncertain-write recovery require a separate approved procedure.

The repository ignores common exports, archives and credential dumps. Ignore
rules are not a security boundary; tracked files remain tracked, and new legitimate
JSON fixtures require reviewed, file-scoped addition by maintainers.

## Troubleshooting

| Symptom | Safe next action |
|---|---|
| Git/image revision mismatch | Check HEAD equals the built revision and image label agrees. Keep new guides outside `app/`; stop rather than change image tags or discard edits. |
| Dirty installation checkout | Inspect `git status --short`. Do not delete tracked files, run broad restore/reset, or hide operational data with a stash. |
| Docker/socket/ownership preflight fails | Verify the authorized local rootful daemon and required protected directory attributes. Rootless/userns mappings need separate qualification. |
| Interactive-terminal error | Use an actual SSH TTY, not redirected input or a background noninteractive launcher. |
| TLS/CA failure | Verify hostname/DNS, approved management connectivity and CA format/readability. Do not disable TLS/firewalls. |
| Incoming preparation fails | Check basename, regular-file/one-link/root ownership, protected parent, and a non-colliding output. Preserve the original. |
| UNRESOLVED/BLOCKED/PARTIAL report | Preserve sanitized evidence and investigate the specific mapping/result. Do not retry configuration-changing requests blindly or assume rollback. |
| Offline sparse Git operation needs a missing object | Stay within the validated 36-file view. Use a separate authorized maintenance checkout for omitted files; do not expand the offline application checkout. |

Escalate confirmed defects with version, built revision and sanitized diagnostics
only. Do not include packages, passwords, cookies, tokens, private keys or
customer-specific addresses in support material.
