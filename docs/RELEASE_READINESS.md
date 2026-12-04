# CCV Core - Release Readiness

## Current release qualification - 2026-12-04

### Authoritative application baseline

- Application: CCV Core
- Release application/image version: 1.0.0
- Status: owner-approved v1.0.0 published; all twelve remote asset digests verified; external deployment unqualified
- Branch: develop/ccv-core
- Qualified functional baseline: b63f07adc39ba6b70fab1eb7eb3792233ef15a4f
- Built application revision: 2a7d0da9389311dec8d8934991cd8a6dcb14afb6
- Owner-verified image ID: sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e
- Functional checkpoint: checkpoint/ccv-core-v092-functional
- Migration package schema: 1.0
- Development status: frozen; restricted release published and verified.

Final owner approval was granted on 2026-12-04 for the restricted support scope,
evidence documentation, annotated tag and twelve-asset release:
[CCV Core v1.0.0](https://github.com/rdwr-alir0824/vision-cc-migrator/releases/tag/v1.0.0).
The remote annotated tag peels to the built application revision. Unchecked
future-operation/trusted-TLS/transcript items below do not reopen the accepted
release or imply an independent qualification pass.

This section describes the current functional application.
Earlier experimental architecture and qualification records
retain their historical scope and must not be interpreted
as the current application implementation status.

QF-01 and QF-02 are closed and owner-accepted. The owner has directed release
closure using retained evidence: only CC 10.15.0.2 is available. Unavailable
QF-03/QF-04 and outstanding QF-05 scenarios are deferred, not passed. No additional
Vision exports, successful-migration repeats, full regressions, configuration resets
or new features are part of this closure. The owner authorized version-only
alignment to 1.0.0 and a separate new release-image build/offline validation.
Do not overwrite/retag the qualified 0.9.2 image or imply the new binary was live-tested.
The owner additionally authorized a bounded interactive presentation refinement.
Pre-UI reference `4229c44557aa51f5694d8d92d4e69f7088678faf` is preserved.
Appearance approval and authorized source push are complete. The owner reports
1.0.0 installation, isolated runtime validation and actual SSH menu rendering
passed on CC 10.15.0.2. These results do not repeat or extend live migration
qualification. Preserve this built image and revision. Later documentation
commits are not build revisions; no rebuild/tag/publication in this task.
The image ID is not a Docker archive SHA-256. All three downloaded distribution
hashes now match the owner-provided values; static archive/provenance and layer
checks pass. Approved documentation snapshot is a97fa9c233d76ca3076f31d66a526e66ada6ddac,
not the image build revision. See [distribution evidence](RELEASE_DISTRIBUTION.md).
Deferred scenarios and prior evidence are unchanged.

### Architecture and deployment

CCV Core is an interactive containerized configuration
migration utility for APSolute Vision and Cyber Controller.

Two owner-approved models are available: appliance-local Docker, or the same
image on a dedicated external Linux x86_64 utility server/VM reaching both
management APIs over verified HTTPS. The external model needs no CCV Core
installation on participating appliances and can retain packages/reports
centrally. It is optional, not a replacement for appliance-local deployment.

External installation/live connectivity qualification remains **pending, not
passed**. Ubuntu 22.04/24.04 LTS are candidate hosts only. Source/configuration
inspection supports the documented path/environment example but does not prove
external-host execution. Appliance-local restricted qualification remains intact.
See [diagrams/comparison](ARCHITECTURE.md#deployment-models) and
[external requirements/instructions](INSTALLATION.md#option-b-external-utility-server).

The application provides:

- Physical and Organization Site/Device export and import.
- Offline Device credential preparation.
- LDAP permission export and import.
- Scheduler configuration export and import.
- Integrated migration package export.
- Read-only destination compatibility assessment.
- Controlled integrated migration execution.
- Local package integrity inspection.
- Individual Scheduler candidate selection.
- Explicit authorization of uncertain Scheduler cardinality.
- Sanitized migration diagnostics.

Existing objects are not intentionally overwritten.
Automatic rollback is not implemented.

### Offline qualification

- Focused regression: 255 tests.
- Passed: 254.
- Failed: 0.
- Environment-related skips: 1.
- Skip reason: Docker/Compose unavailable on Windows.
- Additional mocked TLS diagnostic qualification: passed.

QF-02 consolidated offline release regression completed on 2026-12-03:

- Python: 3.13.14.
- Tested repository HEAD: 2e47d24ae40d97e5360e3998a47bb55a7f24265c.
- Application revision: b63f07adc39ba6b70fab1eb7eb3792233ef15a4f.
- All tracked non-documentation files matched the qualified revision.
- Command: `python -B -m unittest discover -s tests -v`, from the repository
  root with `PYTHONPATH` set to `src`.
- Total: 1,188; passed: 1,186; failures: 0; errors: 0; skips: 2.
- Runner duration: 781.533 seconds; process duration: 787.747 seconds;
  process exit code: 0.
- Skips: Docker/Compose unavailable (runtime schema validation not performed);
  real POSIX TTY/readline editing requires Linux/macOS.
- Existing bytecode caches bypassed with a fresh external PYTHONPYCACHEPREFIX;
  no unexpected untracked test/import files. The main interpreter used -B;
  subprocess caches were isolated externally and removed after the run.
- No previously completed targeted suites repeated, live controller requests,
  dependency installations or Docker image rebuilds.

The complete external log path, SHA-256, exact skipped test identities and
offline guard evidence are recorded in [PROGRESS.md](PROGRESS.md).
QF-02 is verified complete for offline scope. The two environment skips remain
runtime limitations, not application failures or new live qualification.

### Live functional qualification

Tested migration direction:

APSolute Vision 5.4.9 -> Cyber Controller 10.15.0.2

Both appliance platforms successfully executed CCV Core
v0.9.2. The Vision image revision was verified explicitly.
Retain the destination image revision verification with
the final deployment evidence.

Source inventory:

| Component | Records |
|---|---:|
| Physical Sites | 0 |
| Physical Devices | 0 |
| Organization Sites | 30 |
| Organization Devices | 35 |
| LDAP permissions | 13 |
| Scheduler tasks | 23 |
| Total | 101 |

Credential preparation:

- 35 Device entries modified offline.
- 105 CLI/HTTP/HTTPS protocol changes reported.
- Original package SHA-256 preserved.
- Device identities and non-access fields preserved.
- LDAP and Scheduler components unchanged.
- Modified package integrity verified.
- Synthetic credentials were not imported into Devices.

Integrated migration execution:

| Result | Count |
|---|---:|
| SKIPPED | 79 |
| SUCCESS | 19 |
| EXCLUDED | 2 |
| BLOCKED | 1 |
| FAILED | 0 |
| Total | 101 |

Overall status: PARTIAL, as expected for the approved scope.

All 19 authorized Scheduler creations succeeded, including
nine explicitly authorized same-type Device backup tasks.

ERT and GEO source candidates were intentionally excluded.
The DefenseFlow backup task remained blocked because its
required destination Device was missing.

Independent destination validation:

- All 10 final comparison checks passed.
- Physical and Organization configuration unchanged.
- All 36 destination Device records preserved.
- All 13 LDAP permissions preserved.
- Scheduler inventory increased from 3 to 22.
- All 19 new tasks matched their source configuration
  after the authorized creator and runtime normalization.
- All 3 existing Scheduler configurations preserved.
- No Scheduler tasks removed.
- No excluded or blocked tasks created.

### Qualification evidence

Retain the following protected artifacts outside Git.

| Artifact | File SHA-256 |
|---|---|
| vision-v092-qualification.json | c87526f6733f3048753a79734394b45bca916f1e7bff17ce148209aac3e6bf9d |
| vision-v092-qualification-modified.json | 09da85665f55d64f435d7be8fa2d4ca09cb438b2273dffc638b1b92734462797 |
| cc1015-v092-baseline.json | 471123094cff0e4fd321349c8940e5a7092fc7e834a4c8b7cdfce2d61be0a3af |
| vision-to-cc1015-v092-assessment.json | 73701d6f1ffd3cf1b67e1fbb0ca1aa2e51a6082e018832c756d4d24ae31774dc |
| vision-to-cc1015-v092-execution.json | a43dd58a5b142910d423a961629f529ac470b80b91f667526673da7ddffa9e93 |
| cc1015-v092-post-migration.json | 9604259d0e4ef0f4ac4d7e7aeaf3f8e8221b5d655b23236f42184fc3a0ff8179 |

These hashes identify qualification artifacts. They are
not digital signatures or proof of source authenticity.

### Final release qualification matrix

| Source | Destination | Current status |
|---|---|---|
| Vision 5.4.9 | CC 10.10.x | Deferred, not passed: unavailable; earlier component evidence retained |
| Vision 5.4.9 | CC 10.12.x | Deferred, not passed: unavailable |
| Vision 5.4.9 | CC 10.15.0.2 | Existing-destination v0.9.2 qualification passed for retained scope; clean creation deferred |
| Vision 5.4.6 | CC 10.15.0.2 | Deferred, not passed: source unavailable; no additional export |
| CC 10.10.x | CC 10.15.0.2 | Deferred, not passed: source unavailable |
| CC 10.12.x | CC 10.15.0.2 | Deferred, not passed: source unavailable |
| CC 10.15.0.2 | Separate CC destination | Deferred, not passed: only one appliance available; no replication claim |

Version families are qualification targets, not vendor
certification of every patch release.

### Restricted release scope and closure items

The exact evidence-backed live claim is Vision 5.4.9 -> CC 10.15.0.2 against an
existing destination: integrated source export, read-only assessment, preservation
of existing configuration and 19 authorized Scheduler creations with independent
comparison. Offline package/credential preparation and implemented functionality
are separately qualified at their actual evidence level.

This run did not clean-create Sites, Devices or LDAP permissions: Physical was
empty and Organization/LDAP configuration was preserved. Do not convert SKIPPED
records into creation evidence or claim real Device access/job execution.
The existing package at
`/opt/radware/storage/scripts/ccv-runtime/core/vision-v092-qualification.json`
and completed evidence remain unchanged.

QF-03 clean creation, unavailable QF-04 directions/replication and outstanding
QF-05 Device/LDAP/job, ERT/GEO/cardinality and live trusted-TLS scenarios are
deferred, not passed. They are excluded from the live-qualified release statement,
not automatic prerequisites to another mandatory laboratory cycle.
Deferral for preparation is authorized; final restricted-scope/risk acceptance
is still required.

Only genuine publication closure items remain:

- Owner acceptance of exact scope, deferred exclusions and residual risks.
- Official application/report/image version 1.0.0; preserve schema 1.0 and
  historical producer versions; see [RELEASE_NOTES.md](RELEASE_NOTES.md).
- Exact source/image/archive provenance for any distributed qualified binary.
  Retain the destination image ID/revision or exclude an untraceable binary.
- Deployment, trusted-TLS prerequisites, credential custody/retention and
  publication approval.

No confirmed application defect is established by the accepted regression or
retained live success. Lack of clean/other-version/operational evidence is a
documented support limit, not proof of a release-blocking functional defect.
Production use beyond accepted scope or with untrusted TLS is not authorized.

Known limitations:

- The original ERT API rejection remains unconfirmed.
- Same-type cardinality is not a universal singleton rule.
- Explicit overrides do not guarantee API compatibility.
- Migration packages may contain plaintext credentials.
- Reports are not durable transactional execution journals.
- No automatic rollback or transactional snapshot guarantee.
- Qualification requires a controlled configuration window.
- Lab TLS exceptions do not establish controller authenticity.

Production readiness is not yet claimed.

### QF-06 packaging preparation

Local preparation is complete: current [README](../README.md),
[installation guide](INSTALLATION.md), [operating instructions](OPERATIONS.md),
[architecture](ARCHITECTURE.md), [compatibility matrix](API_MATRIX.md),
[release notes/version plan](RELEASE_NOTES.md), evidence records and final
acceptance checklist are aligned. Historical records remain preserved.

The proposed distribution inventory is the exact committed release Git revision,
new core image archive after offline validation, current release guides,
checksum/provenance manifest and owner acceptance reference. Do not use a plain
source archive without Git metadata with the frozen installer. No new installer
or distribution framework is introduced.

Docker is not available on the workstation. Appliance installation/runtime/menu/
export results are owner-reported, not independent local execution. Downloaded
image/provenance/revision SHA-256 values match, as do the archived config digest,
version/revision/base labels and all seven rootfs layer digests. Source bundle
and byte-exact ZIP verification pass. Application-information/normal-exit
transcripts were not provided and are not independently marked passed.
The official tag/release are now published; all remote asset digests verify.
Preserve the built image; the
earlier [build procedure](RELEASE_BUILD.md) is preparation history, not a request
to rebuild. External documentation does not reopen qualification.

Pre-UI version-only validation passed 11/11 selected tests in 0.405 seconds, exit 0,
plus native Bash syntax. All tracked production inputs match the qualified
baseline except six exact version substitutions; Python ASTs match when their
three version constants are masked. Schema remains 1.0. The complete validation
log records the corrected named-selector import setup and successful checks.

Final presentation-only validation passed **135/135** focused tests in 18.242
seconds, exit 0, with no failures/errors/skips. All four existing CLI source diffs
and the new ASCII helper were inspected for presentation-only scope; qualified
engine inputs retain only the six earlier version substitutions. Navigation,
hidden-password, confirmation/TLS/path and report-publication guards plus
credential transformations have unchanged ASTs. Report data/JSON are unchanged.
Core COPY-only isolated imports/help and launcher/installer syntax passed.
No full regression, live migration, controller reset, image build or publication
was performed. Actual previews/log and remaining terminal/image limitations are
recorded in [PROGRESS.md](PROGRESS.md).

### Final owner release acceptance checklist

- [x] QF-01 closed and owner-accepted.
- [x] QF-02 closed and owner-accepted; 1,186 passed/two skips/zero failures/errors.
- [x] Existing Vision 5.4.9 -> CC 10.15.0.2 evidence and checkpoints preserved.
- [x] Unavailable QF-03/QF-04 and outstanding QF-05 scenarios labeled deferred,
  not passed; no additional cycles requested.
- [x] Current release guides, exact scope, limitations and version plan prepared.
- [x] Accept the restricted existing-destination claim, including no live
  clean Site/Device/LDAP creation, other-version or CC-to-CC replication claim.
- [x] Accept unqualified Device/LDAP/job behavior, ERT/GEO/cardinality limits and
  other documented operational limits without treating them as passed.
- [x] Owner authorized official application/image 1.0.0 version-only alignment,
  schema 1.0 unchanged, with a separately built new binary and no old-image overwrite.
- [x] Owner approved final CLI appearance/refinement and exact source
  2a7d0da9389311dec8d8934991cd8a6dcb14afb6; authorized source push completed.
- [x] Owner reports CC 10.15.0.2 installation, isolated runtime and actual SSH
  menu rendering passed for the image ID above.
- [x] LF-009 permits optional external deployment; docs distinguish it from
  qualified appliance-local evidence.
- [ ] Before external operational use, retain separate external installation
  and authorized live-connectivity evidence; no mandatory new release cycle.
- [ ] Review the new image's offline import/version/schema/TLS initialization
  and native-launcher evidence; do not infer a new live migration pass.
- [x] Bind the published binary to its actual image ID/revision,
  version/base provenance and archive SHA-256; retain exact destination image
  traceability or exclude an untraceable binary.
- [x] Downloaded image/provenance/revision hashes match owner-approved values;
  archive config/layer digests and source artifacts independently verify.
- [x] Publication proposal distinguishes the built source from the approved
  documentation snapshot and excludes operational packages/credentials.
- [ ] Approve appliance deployment and production trusted-TLS prerequisites;
  no insecure production bypass or appliance OS/vendor/network changes.
- [ ] Approve credential/artifact custodian, restricted transfer/storage,
  retention/disposal and uncertain-write recovery procedure.
- [x] Authorize exact documentation/release reference and publication, excluding
  operational exports, credentials and protected evidence; preserve existing
  functional checkpoints. Git write/publication actions require explicit approval.
- [x] Record owner acceptance on 2026-12-04 and the restricted support statement.

The release is owner-approved, published and independently verified at the
artifact/tag level. Remaining unchecked future-operation or unavailable
transcript items are not requests to reopen accepted functionality or repeat
qualification; production/live use still needs its own authorization.

### Deferred procedures retained for reference

The earlier QF-03/QF-04/QF-05 procedures below remain available as reference.
They are not the current work plan or required new release cycles.

### QF-03 - Clean-destination integrated qualification procedure

Status: deferred, not passed; no separate clean destination available.
Dependencies: successful QF-02, an approved dedicated destination, exact image
identity, a controlled change window and approved configuration-write scope.
The workstation cannot reach the controllers. Execute the following Bash
commands through the owner's existing SSH access, not on the Windows workstation.
Do not reset or delete an existing appliance's configuration to make it clean.

#### 1. Deployment and scope gate

Record the source and destination product, exact version/build, role, application
revision, image ID, Docker version, operator and approved window in protected
evidence outside Git. Verify actual availability; earlier lab availability is
not current access approval. The source and destination must be different
appliances. Record all destination-only and vendor-default objects, even on a
dedicated clean destination.

On each appliance, use a clean checkout of the qualified revision and an image
whose revision label matches it:

```bash
set -euo pipefail
umask 077
QUALIFIED_REV=b63f07adc39ba6b70fab1eb7eb3792233ef15a4f
cd /opt/radware/storage/scripts/ccv-core
test "$(git rev-parse HEAD)" = "$QUALIFIED_REV"
test -z "$(git status --porcelain)"
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock
export CCV_CORE_IMAGE=ccv-core:0.9.2
./install.sh --check
test "$(docker image inspect "$CCV_CORE_IMAGE" \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" \
  = "$QUALIFIED_REV"
docker image inspect "$CCV_CORE_IMAGE" \
  --format '{{.Id}} {{.Os}} {{.Architecture}} {{.Config.User}} {{json .Config.Entrypoint}}'
docker version --format '{{.Server.Version}}'
./ccv-core.sh --offline
```

In the offline menu select **12** (information), verify version **0.9.2**, then
**13** (exit). Do not use the obsolete quick-start option 8 as an exit.
If the checkout or image is wrong, stop: obtain deployment approval and use the
existing installer from a clean qualified checkout with an approved local base
image. Do not overwrite another image, pull external images or change appliance
packages without approval. Reuse an already verified qualified image; documentation
commits at a newer HEAD are not a reason to rebuild it.
Retain exact Cyber Controller image-revision evidence, not merely menu version.

#### 2. Fresh baseline exports

Choose one new cycle identifier and copy that same value between appliances:

```bash
RUN="qf03-$(date -u +%Y%m%dT%H%M%SZ)"
printf 'Qualification cycle: %s\n' "$RUN"
DATA_DIR="$(realpath ../ccv-runtime/core)"
test "$(stat -c '%u:%g:%a' "$DATA_DIR")" = '10001:10001:700'
SOURCE_PACKAGE="${RUN}-source.json"
BASELINE_PACKAGE="${RUN}-destination-before.json"
POST_PACKAGE="${RUN}-destination-after.json"
printf 'Source: %s\nBefore: %s\nAfter: %s\n' \
  "$SOURCE_PACKAGE" "$BASELINE_PACKAGE" "$POST_PACKAGE"
./ccv-core.sh
```

Respect any approved custom runtime directory instead of assuming the default.
On the source, select **8**, choose the actual source product and verified
version, select **A** (all four components), and enter the displayed
`SOURCE_PACKAGE` filename. On the destination, independently select **8** with
its own product/version and the `BASELINE_PACKAGE` filename.
Authorize read-only export only; enter credentials through hidden prompts.
Record export success and inspect each package using **11**, selecting the
package file for local backup inspection. Require verified integrity,
schema 1.0, application 0.9.2 and all four components.
Record actual Physical/Organization Site and Device, LDAP and Scheduler counts;
zero records are valid but do not qualify creation in that domain.

For a domain to pass clean creation, the fresh source must contain eligible
records absent from the destination. If none exist, record that domain as
not exercised and request owner-approved representative lab configuration;
do not invent inventory or modify the application.

#### 3. Optional offline credential preparation and secure transfer

If specifically approved, use **3** in an offline source session to prepare a
new package with authorized Device mappings. Preserve the original file hash,
identity/hierarchy and non-access fields; validate the modified package and
confirm LDAP/Scheduler components are unchanged. Existing destination Device
credentials are not updated by this operation. Synthetic credentials must not
be imported into actual Devices.

Select the original or approved modified package as `TRANSFER_PACKAGE`.
On the source, hash it and retain the value in protected cycle evidence:

```bash
TRANSFER_PACKAGE="$SOURCE_PACKAGE"  # Or the explicitly approved modified filename.
sha256sum -- "$DATA_DIR/$TRANSFER_PACKAGE"
```

Use the existing approved WinSCP/SSH transfer path to upload this exact file
to the destination's protected `ccv-core-incoming` directory. Do not transfer
through third-party services. On the destination, set `RUN` and
`TRANSFER_PACKAGE` to the exact source values, compare the incoming SHA-256 with
the separately retained source value, then prepare it:

```bash
INCOMING_DIR="$(realpath ../ccv-core-incoming)"
test "$(stat -c '%u:%g:%a' "$INCOMING_DIR")" = '0:0:700'
sha256sum -- "$INCOMING_DIR/$TRANSFER_PACKAGE"
# Stop on a source/incoming hash mismatch; do not prepare the file.
./ccv-core.sh --prepare-file "$TRANSFER_PACKAGE"
sha256sum -- "$DATA_DIR/$TRANSFER_PACKAGE"
test "$(stat -c '%u:%g:%a' "$DATA_DIR/$TRANSFER_PACKAGE")" = '10001:10001:600'
```

Require all three file hashes to agree. A file SHA-256 and the package's internal
JSON SHA-256 are different measures; do not compare them to each other.
Inspect the prepared package with **11** in an offline session.
Original incoming files and historical qualification artifacts remain unchanged.

#### 4. Read-only assessment and explicit write gate

On the destination, launch `./ccv-core.sh`, select **9**, and choose the prepared
package. Enter the verified destination product/version and a fresh
`${RUN}-assessment-before.json` report filename; do not skip report publication.
Leave creator reassignment denied unless the owner approves the actual
destination API account. Use the same decision during execution and repeat
assessment. Require `assessment_only: true`, zero configuration writes requested,
matching package SHA-256, destination origin/version and verified tree roots.
Authentication/session operations are not configuration writes.

Review every CREATE, SKIPPED, conflict, unresolved reference and review-required
record against source intent and the independent destination baseline.
Resolve prerequisites through separately authorized administration, then export
a new baseline and reassess if destination configuration changed. Never broaden
LDAP scopes, substitute unknown settings or reuse source-controller IDs.
Approval must identify eligible Site/Device and LDAP creation, selected Scheduler
tasks, creator policy, uncertain-cardinality exceptions and permitted exclusions.
Enabled scheduled jobs may execute immediately after creation: review schedules,
credentials and endpoints before approving their creation.

#### 5. Controlled integrated creation

Select **10** using the same package, destination/version and creator decision.
Save a fresh `${RUN}-execution.json` report. Review the new initial assessment
and each phase before accepting its explicit authorization prompt:

1. Physical Sites and Devices.
2. Organization Sites and Devices.
3. LDAP permissions, after verifying destination role/policy associations.
4. Individually selected Scheduler tasks, after destination dependencies exist.

For Scheduler selection, choose explicit numbered candidates rather than blindly
accepting all. Unqualified same-type candidates are excluded by default.
Authorize uncertain cardinality only for named reviewed candidates; this is not
proof that the API accepts them or a universal singleton rule. ERT/GEO remain
excluded unless separately approved for QF-05 compatibility qualification.
Do not force creation of blocked dependencies or overwrite existing objects.

Record per-domain and overall outcomes, actual created identities, exclusions,
blocks and native sanitized diagnostics. A PARTIAL result is acceptable only
for explicitly approved exclusions/blocks with all authorized creations verified.
On a failure, uncertain write, interruption or missing report, follow QF-05
recovery below; do not repeat the write to obtain a report.

#### 6. Independent post-export and comparison

After execution, independently select **8** on the destination, exporting all
components to `POST_PACKAGE`. Inspect its integrity and retain its file hash.
Securely collect source, before/after packages, assessment/execution reports,
version/image evidence and the written authorization for review outside Git.
Do not rely solely on the execution report or inventory totals.

Produce a protected comparison table with one row per source intent and
destination-baseline object, its source/destination identities, expected
disposition, actual disposition and field differences:

| Domain | Generic comparison and acceptance |
|---|---|
| Sites | Resolve each tree's root and full ancestor-name path separately. Map source Site IDs to unique destination IDs by hierarchy; verify every authorized Site's name and parent path. Never equate controller-local IDs or match only by name. |
| Devices | Resolve intended parent through the Site map; verify name, type, management IP and placement, plus approved access configuration for newly created Devices. Resolve Scheduler references to destination identities. Existing Devices and their access values must remain unchanged. |
| LDAP | Match unique permission identity; compare scope, all role/group and network-policy associations. Any changed or broadened authorization blocks acceptance. Configuration agreement does not prove actual user access. |
| Scheduler | Match unique task identity; compare every configuration field and Device reference against approved intent. Allow only documented controller-local ID/reference changes, explicitly approved creator reassignment and known runtime fields. Unknown differences require review, not silent removal. |
| Destination-only/existing objects | Every baseline identity must remain present with its configuration, permissions and placement preserved. Scheduler runtime-state changes are not configuration changes. No removals or intentional overwrites are permitted. |
| Accounting | For each domain, after identities must equal baseline identities plus exactly the independently verified authorized creations. Every reported SUCCESS must correspond to one actual creation; every excluded/blocked candidate must remain absent unless already in the baseline. |

The Scheduler comparison implementation distinguishes controller/runtime fields
in [scheduler_schema.py](../src/cc_vision_import/scheduler_schema.py); baseline
preservation must retain object IDs and ignore only volatile execution state as
in [scheduler_reconciliation.py](../src/cc_vision_import/scheduler_reconciliation.py).
Review exact normalization decisions; do not blanket-remove IDs, unknown fields
or access values to obtain equality. Whole-package hashes will differ after a
new export and cannot substitute for configuration comparison.

#### 7. Repeat read-only assessment and acceptance

Use **9** again with the same selected source package, destination and creator
policy, saving `${RUN}-assessment-after.json`. Confirm zero configuration writes.
All successfully created and matching objects must now be SKIPPED; no unexpected
CREATE may remain for that approved set. Explicitly excluded candidates may
remain CREATE and unresolved dependencies may remain unresolved; account for each.
This demonstrates assessment-level idempotency, not an unapproved second import.

QF-03 passes only after independent comparison proves all approved creations,
correct hierarchy/references, destination-only preservation, repeat-assessment
agreement and no unexpected differences. Missing domain exercise, exact image
evidence, reports or owner review remains a blocker. Record actual results;
no live QF-03 pass is claimed by this procedure.

### QF-04 - Cross-version and replication procedure

Status: remaining integrated directions deferred, not passed; appliances
unavailable. Existing successful direction remains qualified within its scope.
Dependencies: QF-03 procedure, separate destination and per-direction owner
approval. Reuse the same procedure and comparison criteria, not another engine
or every historical component suite. Preserve the qualification matrix above.

Previously available versions were CC 10.10.1-2 build 36, CC 10.12.0.0 build 2103
and CC 10.15.0.2. Verify current exact builds and availability before selecting
the required Vision-to-CC, older-CC-to-10.15, and separate-10.15 replication pairs.
For each direction retain its own new cycle, baseline, source package, approvals,
image evidence, counts and comparison. Do not reuse a source package whose
configuration/version no longer matches. CC replication requires distinct
appliances, not source and destination pointed at the same controller.

Prior component evidence or an existing-destination pass does not close an
integrated clean-creation gate. Record unsupported/conflicting candidates by
exact tested pair and owner disposition. Claim only tested patch/build scope,
never an entire version family. Stop for an unavailable appliance or a missing
approved configuration window rather than manufacturing evidence.

### QF-05 - Operational, TLS and recovery procedure

Status: outstanding scenarios deferred, not passed; restricted release
limitations require final owner acceptance.
Dependencies: independently verified destination configuration, separate
operational authorization and approved trusted CA/credential handling.

| Check | Authorized procedure and required evidence |
|---|---|
| Device authentication | Select representative newly created Devices/protocols with owner-approved real credentials. Use existing controller/vendor access diagnostics to verify actual CLI/HTTP/HTTPS/SNMPv3 authentication as applicable. Record tested protocols and sanitized success/failure, not passwords. Package editing or a controller object POST is not authentication proof. |
| LDAP access and roles | Using approved test users, verify permitted access and denied out-of-scope access through the existing controller interface. Check group-to-role and network-policy behavior, including negative cases. Do not create users, broaden roles or change the directory without separate approval. |
| Scheduler execution | Review activation, endpoint, owner and credentials before allowing a selected migrated job to run in its approved window. Confirm actual execution and expected job output using existing controller history/target evidence, with no changes to existing schedules. Record task type and exact tested build; creation alone is insufficient. |
| ERT/GEO and cardinality | Obtain owner-selected candidates, supported version/API evidence and a safe execution scope. Use fresh assessments, numbered selection and explicit per-candidate uncertain-cardinality approval where needed. Compare post-export fields and actual job behavior. Preserve exclusions until reviewed evidence supports a disposition; prior ERT failure is unconfirmed and exclusion does not establish universal non-support. |
| Credentials and retention | Agree owner/custodian, protected locations, least-privilege access, approved transfer, retention period and authorized disposal. JSON/INI files may contain plaintext credentials; hashes are neither encryption nor signatures. Keep operational artifacts out of Git and third-party services; never capture hidden password input or cookies in evidence. |
| Appliance deployment | Obtain vendor/owner approval for appliance-local containers and operational use. Record non-root/read-only/dropped-capability runtime, approved image/base provenance and dedicated storage. No OS, Docker, vendor-container, routing/firewall or certificate-store changes are part of qualification. |

For trusted TLS, the administrator supplies an approved PEM CA bundle outside
the repository and writable runtime storage. Verify the bundle fingerprint
through an approved channel and container readability; do not modify appliance
certificate stores. On each participating appliance:

```bash
export CCV_CORE_CA_FILE="/absolute/approved/path/controller-ca.pem"
export CCV_ALLOW_INSECURE_TLS_EXCEPTION=false
./ccv-core.sh
```

Replace the path with the approved actual file. Choose verified TLS and perform
an authorized read-only export/assessment against the expected controller name.
Retain successful CA loading, controller identity/version and sanitized outcome.
In a separately authorized negative lab check, a wrong CA/name must reject the
connection with no configuration writes. Do not bypass a failure with an insecure
exception; a lab exception does not qualify production trust.

Failure/uncertain-write recovery:

1. Stop further configuration writes; record cycle, last confirmed phase/object,
   native sanitized error and whether the write outcome is uncertain.
2. Preserve immutable inputs and available reports. A missing report is not proof
   of no writes, and HTTP acceptance is not asynchronous completion proof.
3. Independently export/inspect the destination through authorized read-only
   operations; reconcile each attempted object and destination-only preservation.
4. Run a fresh read-only assessment. Report duplicate/conflicting, incomplete or
   missing objects and unknown outcomes explicitly.
5. Require owner approval for the exact next write scope. Never blindly retry,
   automatically roll back, delete objects or restore appliance configuration.
6. Deliberate interruption/fault-injection tests require separate lab approval.
   Existing offline failure tests are evidence only for their mocked scope.

### QF-06 - Release packaging and acceptance procedure

Status: local packaging preparation complete; final owner approval/publication
pending. This procedure is governed by the restricted scope/checklist above.
Dependencies: accepted QF-01/QF-02 and retained functional evidence, explicit
deferral/risk acceptance, artifact provenance and publication/deployment approval.

1. Assemble protected evidence indexed by cycle and exact product/build, source
   revision/image ID, input hashes, write approval, reports, independent comparison
   and operational outcomes. Distinguish offline, owner-reported and independently
   reviewed live evidence; do not mark untested behavior verified.
2. Record unavailable matrix directions and outstanding operational scenarios as
   deferred, not passed; accept the exact restricted claim and residual risks.
   Do not demand more lab cycles or infer broad support from the offline suite.
3. Obtain final owner release scope/version, deployment and publication approval.
   Version-only alignment and the separate new-image build are now authorized.
   Final release tag/publication still require approval.
4. After approval, bind any release packaging to its exact revision, immutable
   image ID, approved base-image provenance and artifact checksums. If application
   or packaging changes, qualify the affected behavior and resulting image.
   Documentation-only updates must not rebuild the frozen qualified v0.9.2 image.
5. Publish only approved application/documentation artifacts; never operational
   exports, credentials or protected lab evidence. Preserve all existing
   checkpoints and historical records. Retain the approved recovery/retention
   procedures and record the final release reference and owner acceptance.

---


## Historical v0.9.1 release readiness

Application version: 0.9.1
Package schema: 1.0
Release classification: Pre-production qualification

## 1. Purpose

CCV Core provides portable configuration export, preparation,
compatibility assessment and controlled import between
APSolute Vision and Cyber Controller environments.

The application supports individual component workflows
and integrated migration packages.

## 2. Functional scope

- Physical and Organization Sites and Devices.
- Offline CLI, HTTP, HTTPS and SNMPv3 credential preparation.
- Interactive and INI-based credential mappings.
- LDAP object permissions and role associations.
- Scheduler tasks and supported Device references.
- Integrated migration package export.
- Read-only destination compatibility assessment.
- Controlled integrated migration execution.
- Consolidated JSON assessment and execution reports.

Unsupported or conflicting configuration must be identified
and reviewed rather than silently rewritten.

## 3. Deployment architecture

Development:
    Windows workstation, VS Code, Python and Git.

Source control:
    GitHub repository with version-controlled application,
    tests, Dockerfile and deployment scripts.

Production execution:
    CCV Core container running locally on the source or
    destination Vision/Cyber Controller appliance.

The deployment does not require an external utility server.

The same approved application revision must be used across
all qualification environments.

Docker images are built from the selected repository
revision using the existing installation workflow.

Do not install or upgrade the appliance operating system,
Docker engine or vendor services as part of CCV Core deployment.

Vendor approval and appliance change authorization
are required before production installation.

## 4. Operator workflow

1. Install the approved CCV Core revision.
2. Verify application version using menu option 12.
3. Export configuration using option 8.
4. Inspect package integrity using option 11.
5. Optionally modify Device credentials using option 3.
6. Securely transfer the selected package to the destination.
7. Prepare the uploaded file using the existing launcher.
8. Run compatibility assessment using option 9.
9. Review all conflicts, unresolved references and exclusions.
10. Resolve configuration prerequisites separately.
11. Run controlled integrated migration using option 10.
12. Review the fresh assessment and authorize each phase.
13. Retain the execution report and verify destination state.

Individual component operations remain available through
menu options 1 through 7.

## 5. Container and file handling

Use the existing install.sh and ccv-core.sh deployment scripts.

Use an explicitly selected Git revision, not an uncontrolled
moving branch, for release qualification.

Run the installer preflight before building the image:

    ./install.sh --check

The ordinary installer must use the approved local base image.
External image pulls require separate authorization.

Start the interactive application:

    ./ccv-core.sh

Start an offline application session:

    ./ccv-core.sh --offline

Prepare a securely uploaded JSON or INI file:

    ./ccv-core.sh --prepare-file FILENAME

Use the existing dedicated incoming and runtime directories.
Do not change appliance-wide permissions to enable transfers.

Verify file hashes before and after transferring packages.

## 6. Security requirements

- TLS certificate verification is the default.
- Unverified TLS requires explicit operation-scoped approval.
- Use trusted CA configuration wherever possible.
- Enter controller credentials through hidden password prompts.
- Use a controller account authorized for the selected operation.
- Protect JSON packages and INI files as sensitive data.
- Device and Scheduler backups may contain credentials.
- Packages are not encrypted by CCV Core.
- Integrity hashes are not signatures or proof of authenticity.
- Never commit migration packages or credential mappings to Git.
- Restrict access to runtime and incoming directories.
- Treat reports as sensitive infrastructure metadata.
- Apply the organization's retention and disposal policy.
- Do not modify appliance SSH or firewall settings solely
  to bypass file-transfer restrictions.

## 7. Migration behavior and limitations

The application does not intentionally overwrite or delete
existing destination objects.

Existing Device credential values are not automatically
updated by the integrated import workflow.

Credential transformation changes the portable package,
not the configuration of existing live Devices.

A modified package receives a new identity and integrity hash.
Source product and version are retained.

LDAP and Scheduler data remain unchanged during Device
credential transformation.

Device counts across trees represent entries and may not
represent unique physical appliances.

Assessment is advisory. It does not establish complete
destination compatibility or actual Device authentication.

The execution engine reassesses dependencies before phases.
Concurrent changes by other administrators are not prevented.

Use an exclusive migration change window.

Enabled Scheduler tasks may execute after creation.
Review task ownership, activation, credentials,
remote endpoints and schedules before authorization.

No automatic rollback is available.

Following an uncertain write, interruption or missing report:
    Stop the migration.
    Inspect destination state.
    Run a fresh compatibility assessment.
    Do not blindly repeat previous writes.

A process termination may prevent publication of a final report.
Reports are not a durable transaction journal.

## 8. Qualification environments

Target lab product families:

- APSolute Vision 5.4.9
- Cyber Controller 10.10.x
- Cyber Controller 10.12.x
- Cyber Controller 10.15.x

These are qualification targets, not a claim of completed
compatibility certification.

Record exact software builds, appliance OS versions,
Docker versions, application revision and image identity.

## 9. Clean qualification policy

Every release qualification must use fresh migration inputs
and a documented destination baseline.

Do not repair or reuse failed historical test artifacts merely
to obtain a passing result.

Use generic migration logic and synthetic qualification
fixtures where appropriate.

Do not hardcode customer Site names, Device names, addresses,
object identifiers or expected inventory counts.

Record actual source and destination counts dynamically.

## 10. Qualification stages

Q01 - Release deployment
    Verify exact Git revision, image version and runtime security.

Q02 - Source export
    Export a new integrated migration package.
    Verify integrity and component completeness.

Q03 - Credential preparation
    Apply approved Device credential mappings offline.
    Confirm that the original package remains unchanged.
    Verify LDAP and Scheduler components remain unchanged.

Q04 - Secure package transfer
    Compare source and destination file SHA-256 values.
    Prepare the package in the destination runtime directory.

Q05 - Read-only compatibility assessment
    Confirm no configuration writes occur.
    Review dependencies, conflicts and unsupported objects.

Q06 - Controlled integrated execution
    Authorize the initial migration scope and each eligible phase.
    Verify Site hierarchy and Device identity/placement.
    Verify LDAP configuration and supported Scheduler tasks.

Q07 - Independent destination validation
    Compare resulting destination configuration with source intent.
    Verify actual Device access using approved procedures.
    Verify LDAP role behavior and applicable Scheduler operation.

Q08 - Repeat assessment
    Verify existing matching objects are identified.
    Confirm no unexpected creation candidates remain.
    Review all unresolved or unsupported records.

Q09 - Failure and interruption behavior
    Use controlled lab tests only.
    Verify that uncertain writes stop subsequent operations.
    Verify no automatic overwrite, deletion or rollback.

Q10 - Release evidence
    Record exact versions, counts, reports, exceptions,
    known limitations and operator approval.

## 11. Acceptance criteria

The production release requires:

- Approved appliance deployment procedure.
- Successful Docker runtime qualification.
- Successful clean integrated migration on approved paths.
- No unexpected configuration overwrite or deletion.
- Correct object identity and placement.
- Validated Device authentication where applicable.
- Validated LDAP roles and permission associations.
- Validated supported Scheduler behavior.
- Explicit disposition of unsupported and conflicting records.
- Protected configuration files and reports.
- Documented recovery procedure.
- Final release approval.

A passing offline suite alone does not authorize
production deployment.

## 12. Release status

v0.9.0:
    Planned functional implementation completed.
    Focused offline qualification passed.

v0.9.1:
    Release preparation and documentation.
    Runtime and live qualification pending.

v0.9.2:
    Proposed release candidate deployment and qualification.

v1.0.0:
    Conditional production release following acceptance.
