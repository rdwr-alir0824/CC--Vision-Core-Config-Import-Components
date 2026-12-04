# CCV Core operating instructions

## Scope and authorization

Use release runtime 1.0.0 and the [restricted compatibility statement](API_MATRIX.md).
Its functional baseline is v0.9.2 with version metadata and presentation-only
refinement; new image validation is separate
from the retained live migration evidence.
The retained Vision 5.4.9 -> CC 10.15.0.2 existing-destination qualification is
complete; do not repeat it for release closure. The existing package at
`/opt/radware/storage/scripts/ccv-runtime/core/vision-v092-qualification.json`
and its evidence remain unchanged.

Implemented commands do not certify every live domain/version. Clean
Site/Device/LDAP creation, other pairs, actual Device/LDAP authentication and job
execution are outside the retained live-qualified claim. Their deferral is not
permission to use them automatically in production. New operations require an
owner-approved target, scope and controlled window.

## Deployment choice and fixed image provenance

Use either appliance-local deployment or the optional external utility server
described in [ARCHITECTURE.md](ARCHITECTURE.md#deployment-models). The owner reports
1.0.0 installation/isolated runtime/actual SSH menu passed on CC 10.15.0.2.
External-host installation and live connectivity are pending, not passed.
Both models use application revision `2a7d0da9389311dec8d8934991cd8a6dcb14afb6`
and image ID
`sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e`.
Do not rebuild or point the installer at a newer documentation commit.

## Starting and exiting

From the pinned application directory:

```bash
./ccv-core.sh --offline   # Local inspection/preparation; no controller access.
./ccv-core.sh            # Live menu; each operation still requires approval.
```

Live mode requires an interactive terminal. Enter credentials only at hidden
password prompts. Never record passwords/cookies, raw payloads or package contents
in a troubleshooting transcript. Menu **12** shows information; **13** exits.

The menu groups Site/Device, LDAP, Scheduler, complete migration and utilities.
Display labels are 01-13; enter the existing numbers **1-13** without leading
zeros. No new product choices or input aliases were introduced. The terminal
presentation is plain ASCII on both plain and color-capable terminals: no color
dependency, clearing, delays or ANSI sequences.

Connection prompts identify **Source Device** for exports and **Destination
Device** for imports. Compatibility assessment first identifies the selected
offline source backup, then requests a separate live destination connection.
Product choices retain values 1/2; the displayed names are APSolute Vision and
Cyber Controller. Missing software-version metadata is not a compatibility pass.

| Menu | Operation | Important boundary |
|---|---|---|
| 1 | Export Sites and Devices | Select Physical, Organization or both; read-only collection |
| 2 | Import Sites and Devices | Separate destination/root approval; creation is not clean-live-qualified by the retained run |
| 3 | Modify exported credentials | Offline new output; not live modification of existing Device credentials |
| 4 / 5 | Export / import LDAP | Import requires destination role/policy and authorization-scope review |
| 6 / 7 | Export / import Scheduler | Dependencies, activation, creator and eligible type/cardinality require review |
| 8 | Export complete migration package | Choose components and actual source product/version; new filename |
| 9 | Assess migration package | Read-only discovery; no configuration writes; advisory, not an import |
| 10 | Import migration package | Initial scope and per-phase confirmations, then numbered Scheduler selection |
| 11 | Manage backup files | Local package inspection, no controller access or file deletion |
| 12 | Application information | Reports actual application version 1.0.0 |
| 13 | Exit | Clean menu exit |

## File handling and offline preparation

JSON/INI selectors use aligned numbered filenames without reading or displaying
backup contents. JSON selection still accepts a number or filename, or Q to
cancel; visible prompts retain :back and :cancel navigation. An empty list does
not prevent entering an existing filename. INI navigation returns to the
credential menu on :back. File sizes/new metadata reads were deliberately not
added: existing selectors do not already supply those values safely.

- Keep runtime/incoming permissions from [INSTALLATION.md](INSTALLATION.md).
- Transfer through approved SSH/WinSCP channels into protected incoming storage.
  Do not upload directly into runtime storage or through third-party services.
- Compare file SHA-256 before transfer, incoming copy and prepared copy.
  File hashes differ from internal package JSON hashes; neither is a signature.
- Use `./ccv-core.sh --prepare-file FILENAME.json` or an approved INI filename.
  Preparation preserves the incoming original and refuses existing output.
- Inspect the selected package using menu 11: require integrity, expected source
  identity/product/version, schema 1.0 and intended components.
- New packages/reports identify the producing application as 1.0.0. Historical
  packages retain their original application version and integrity; do not edit
  them to relabel the producer. Schema 1.0 remains readable.
- Credential preparation writes a separate package. Verify original hash,
  hierarchy/identities, non-access fields and unchanged LDAP/Scheduler components.
  Production credentials require approval; synthetic credentials must never be
  imported into actual Devices.
- Packages/INIs may contain plaintext credentials. Apply owner-approved custody,
  least-privilege access, retention and disposal; keep them out of Git/releases.

These are instructions for authorized future operations, not requests to rehash,
re-export or repeat accepted qualification evidence now.

## Assessment and controlled execution

For any separately authorized operation, retain a fresh destination baseline and
save assessment/execution reports rather than skipping publication. Bind the
selected package, actual destination/version and roots to the approved scope.
Read-only assessment may authenticate, but requests zero configuration writes.
CREATE means eligible, not guaranteed API compatibility.

Terminal tables separate eligible creation candidates, existing/skipped objects,
excluded/blocked candidates and execution outcomes, preserving every status and
diagnostic. Destination inventory is shown only when supplied by the report;
discovered roots are not advertised as a complete inventory. Counts are obtained
from package inventory and existing result/report data, not qualification totals.
JSON report schemas/content are unchanged. Retain the report-location output.

Authorization reviews identify the destination, component, source/selected
candidate counts and existing Scheduler activation warnings. Enter still
declines [y/N] prompts. No confirmation is automatic or removed, and :back /
:cancel retain their existing behavior. PARTIAL, STOPPED, FAILED and uncertain
outcomes must not be interpreted as complete success.

Integrated execution order:

1. Physical Sites and Devices.
2. Organization Sites and Devices.
3. LDAP permissions.
4. Selected Scheduler tasks.

Review each refreshed phase and decline unknown mappings or conflicts.
Destination IDs come from destination discovery; source IDs are not reused.
Existing identity/placement matches are skipped, not overwritten; this does
not establish existing Device credential equality. Credential edits do not
update already-existing live Device access configuration.

LDAP roles/network policies must agree with approved intent. Do not broaden
permissions or silently normalize unknown values. Scheduler selection is
individual: unqualified same-type candidates are excluded by default.
Only explicitly reviewed candidates may receive uncertain-cardinality overrides.
Creator reassignment requires explicit approval of the destination API account.
Neither override proves type/version compatibility or universal task cardinality.
ERT/GEO remain outside this release's qualified scope; a missing required Device
remains blocked. Do not manufacture prerequisites to repeat the old migration.

Enabled jobs may execute after creation. Review schedule, credentials, owner
and external targets before approving creation; actual job execution is not
qualified by a successful POST/readback.

SUCCESS requires the operation's actual verification, not HTTP acceptance alone.
PARTIAL is not complete migration: reconcile each approved exclusion/block.
Use an independent authorized destination export/comparison for new operations,
including baseline-only object preservation; counts or report status alone
cannot establish configuration agreement.

## TLS and credentials

Verified TLS is the default. For an administrator-approved PEM CA bundle:

```bash
export CCV_CORE_CA_FILE="/absolute/approved/path/controller-ca.pem"
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
./ccv-core.sh
```

Use the actual approved bundle outside source/runtime storage; the launcher
mounts it read-only and validates it. Do not modify appliance certificate stores.
A certificate/hostname failure must stop the operation, not trigger a production
exception. Explicit session/origin lab exceptions do not prove controller identity
or production trust. Live CA qualification is deferred, not claimed passed.

## External utility server workflow

These are instructions for separately authorized future operations, not a request
to repeat accepted qualification. Complete the [external installation prerequisites](INSTALLATION.md#option-b-external-utility-server)
first. No CCV Core installation is needed on source/destination appliances in
this model; their existing authorized HTTPS management APIs must be reachable
from the container, not just from the server's shell.

In each SSH session:

```bash
cd /opt/ccv-core/app
export CCV_CORE_IMAGE=ccv-core:1.0.0
export CCV_CORE_DATA_DIR=/opt/ccv-core/runtime/core
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
```

Set `CCV_CORE_CA_FILE` to an approved readable PEM CA bundle outside app/runtime
when the image's default trust store is insufficient. Keep the existing hostname
and chain validation enabled. Allow only approved source/destination management
IP/hostname and HTTPS ports (443 or configured API port), plus required DNS.
The live launcher uses Docker bridge egress, no published inbound ports and no
Docker-socket mount; apply appropriate host/network egress controls. Never
disable a firewall, use privileged mode or select unverified TLS to solve routing.

1. Launch `./ccv-core.sh` for separately authorized source export (menu 8 or the
   existing individual exports). Select the actual source product/version and
   management address; credentials are entered at hidden prompts. Exported
   relative filenames land in `/data`, the protected runtime directory above.
2. Exit. Use `./ccv-core.sh --offline` for menu 11 integrity inspection or menu 3
   credential preparation into a new output file. No source connection is needed
   for these operations; the original is preserved.
3. Relaunch live for menu 9. Select the local source backup and separately enter
   the destination product/version/address and credentials. Review the
   read-only assessment and save its report; it is not execution approval.
4. Only under separately approved scope, use menu 10 (or an individual import)
   with all existing discovery/scope/phase/Scheduler approvals. Preserve the
   report and reconcile uncertain or partial outcomes. Implemented readbacks
   and reports do not replace independent authorized verification.
5. When both APIs are reachable, the package can stay on this server throughout.
   If only one is reachable, use protected transfer to another approved runtime;
   never add public exposure or weaken segmentation to force centralized access.

### Incoming files and transfer

The existing preparation command reads only `/opt/ccv-core/ccv-core-incoming/`;
`/opt/ccv-core/incoming/` is not a supported override. Approved SSH/SFTP uploads
must be root-owned regular non-symlink files with one hard link and mode 600.
Use safe `.json`/`.ini` filenames without directory components. For example,
after an authorized upload of the synthetic-named file below and trusted hash
comparison (not for the preserved laboratory package):

```bash
./ccv-core.sh --prepare-file transferred-package.json
```

This uses network none, preserves the uploaded original and publishes a new
runtime copy owned by 10001:10001, mode 600; it refuses an existing output.
It is not necessary for backups exported directly to runtime by this application.
No incoming-directory environment variable is supported.

For transfers to another appliance/server, compare the selected file's SHA-256
before transfer, after upload and after preparation. Keep the destination copy
in protected incoming storage and use that destination's existing preparation
command. Internal package hashes and file SHA-256 serve different purposes;
neither authenticates an untrusted sender. Never attach credentials, raw packages
or sensitive reports to Git, GitHub releases or general troubleshooting output.

### Persistent backups and custody

Quiesce CCV operations before backing up runtime/incoming data; do not take a
backup while an export/import/report write is in progress. Use the organization's
approved encrypted backup and SSH/SFTP process to a separate protected location.
Preserve numeric ownership/modes (runtime 10001:10001/700, runtime files 600;
incoming root:root/700 with eligible uploaded files root-owned/600).
Retain immutable original packages, prepared packages, assessments, execution
reports and transfer hashes with restricted access and approved retention.
Do not store data inside the application checkout/image or treat a container
restart/image rollback as controller rollback. Restoring a backup must not
silently overwrite current runtime files or trigger imports.

## Failure and uncertain-write disposition

1. Stop further configuration writes on failure, interruption, uncertain outcome
   or missing report. Record only sanitized diagnostic codes, phase/object and
   last confirmed result in protected evidence.
2. Preserve immutable inputs and available reports. A missing report is not proof
   that no write occurred; never repeat a migration solely to recover its report.
3. Use separately authorized read-only destination inspection/export to reconcile
   attempted objects and existing configuration. Do not blindly resubmit a POST.
4. Assess the same intended package against current destination state; identify
   confirmed existing objects, conflicts, missing objects and unknown outcomes.
5. Obtain explicit owner approval for the exact next write scope, if any.
   No automatic rollback, reset, overwrite, deletion or retry is available.

Reports are not durable transactional journals. Concurrent writers, hard DNS
cancellation, remote logout invalidation and asynchronous completion beyond the
implemented readbacks are not guaranteed. Document unknown outcomes explicitly.
Application-image rollback does not restore controller configuration.
