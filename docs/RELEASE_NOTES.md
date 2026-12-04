# CCV Core restricted v1.0.0 release notes

Status: appearance approved; the owner reports built-image installation,
isolated runtime and actual SSH menu rendering passed on CC 10.15.0.2.
Downloaded distribution checksums and static archive identity now pass locally.
Final owner approval was granted; the annotated tag and
[CCV Core v1.0.0 release](https://github.com/rdwr-alir0824/vision-cc-migrator/releases/tag/v1.0.0)
are published with all twelve remote asset SHA-256 digests verified.
Application/image version is 1.0.0. Optional external deployment is
documented but not externally qualified; no image rebuild accompanies it.

## Release identity

| Item | Current / proposed value |
|---|---|
| Release/application/report version | 1.0.0 |
| Official new core image | ccv-core:1.0.0 |
| Built application revision | 2a7d0da9389311dec8d8934991cd8a6dcb14afb6 |
| Owner-verified image ID | sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e |
| Approved documentation snapshot | a97fa9c233d76ca3076f31d66a526e66ada6ddac; not the image build revision |
| Approved Python base image ID / verified image label | sha256:1027b00b5e347f838a953a6788820eaa24d51a61a13570020011bb85b86ae598 |
| Preserved functional baseline | v0.9.2, b63f07adc39ba6b70fab1eb7eb3792233ef15a4f |
| Preserved previously qualified binary | ccv-core:0.9.2, not replaced or retagged |
| Functional checkpoint | checkpoint/ccv-core-v092-functional, unchanged |
| Migration package schema | 1.0, unchanged |
| Exact live-qualified pair | Vision 5.4.9 -> Cyber Controller 10.15.0.2, existing destination |

The release adds metadata alignment, presentation-only CLI refinement,
documentation/packaging preparation and accepted scope boundaries, not migration
features or functional changes.
The v1.0.0 binary has new provenance and is not the previously live-qualified image.
Historical experimental
workflows/tests and the `cc_vision_import` package are preserved.

## Included functional implementation

- Independent Physical/Organization Site and Device export/import.
- Offline credential preparation with separate output.
- LDAP and Scheduler export/import.
- Integrated package export, integrity inspection, read-only assessment and
  explicitly authorized execution.
- Individual Scheduler selection, conservative default exclusions and explicit
  uncertain-cardinality/creator authorization.
- Verified TLS default, optional approved CA mounting, protected storage,
  sanitized diagnostics and conservative uncertain-write handling.
- Appliance-local native Docker execution, or optional centralized external
  Linux x86_64 utility server using the same existing image. External installation
  and live connectivity qualification are pending; no new migration capability.

Feature inclusion is not proof of live clean creation, every task type or actual
Device/LDAP/job behavior. See the [compatibility matrix](API_MATRIX.md).

## Optional external deployment documentation - LF-009

Owner decision permits a dedicated Linux server/VM to reach source/destination
management APIs over verified HTTPS. Packages and reports can remain on that
server, with no CCV Core installation on either appliance. Appliance-local
deployment and its qualification remain valid. Ubuntu 22.04/24.04 LTS are
candidate external hosts only, not qualified platforms.

The current installer has no Radware storage-prefix dependency. Its clean
checkout/image revision binding and rootful Docker assumptions remain.
`CCV_CORE_DATA_DIR` supports custom protected persistent storage; incoming is
fixed as sibling `ccv-core-incoming`. The proposed literal `incoming/` path is
not configurable; no application/installer change is made. Native launcher
supports offline isolation and authorized live bridge access; supplied Compose
core remains offline-only. See [installation](INSTALLATION.md#option-b-external-utility-server)
and [operations](OPERATIONS.md#external-utility-server-workflow).

This is a documentation-only architecture update, not a new application version
or external deployment pass. No code, image, package schema or retained
qualification evidence changed. Keep current guides separate from the pinned
built checkout; archive SHA-256 is distinct from image ID and is not invented.

## Retained accepted qualification

QF-01/QF-02 are closed and accepted. The consolidated offline run on Python
3.13.14 ran 1,188 tests: 1,186 passed, zero failures/errors, two environment skips,
781.533 seconds, process exit 0. Docker/Compose and POSIX terminal skips remain
explicit runtime limitations. Evidence/log/hash are in [PROGRESS.md](PROGRESS.md).
No regression was repeated for release closure.

The retained Vision 5.4.9 package contains 101 records. Existing-destination
assessment was 21 CREATE / 79 SKIPPED / 1 UNRESOLVED, with zero configuration
writes requested. Execution was 19 SUCCESS / 79 SKIPPED / 2 EXCLUDED / 1 BLOCKED /
zero failures, overall PARTIAL as authorized. All 19 Scheduler creations were
independently verified; comparison passed 10/10 checks and existing configuration
was preserved. Original package, modified offline package and before/after/report
hash records are retained unchanged in [RELEASE_READINESS.md](RELEASE_READINESS.md).

The source Physical tree was empty; Organization/LDAP objects were preserved,
not clean-created. Therefore this evidence does not establish clean Site/Device/
LDAP creation. Synthetic credential preparation did not prove Device access.
Actual migrated jobs were not executed as part of the qualified scope.

## Deferred scope and limitations

Owner-authorized deferral is **not a pass**:

- QF-03 clean-destination and clean Site/Device/LDAP creation.
- QF-04 unavailable Vision/older-CC directions, Vision 5.4.6, and CC-to-CC
  replication without a distinct destination.
- Outstanding QF-05 Device authentication, LDAP user/role access, actual job
  execution, unqualified ERT/GEO/cardinality and live trusted-TLS checks.

Only CC 10.15.0.2 is currently available. No new export, repeated successful
migration or appliance reset is required for this restricted release. The separate
1.0.0 image is already built; do not rebuild it or replace the
old 0.9.2 image. Earlier component evidence does not certify integrated version-family
support. ERT/GEO exclusions do not prove universal non-support; the historical
ERT API failure is unconfirmed. DefenseFlow remains blocked by its missing Device
in the retained run, not declared unsupported.

Known accepted-behavior limits require final owner risk acceptance: plaintext
credentials in protected packages, no automatic rollback or write retries, no
durable execution journal/transactional snapshot, concurrent-change risk,
bounded readbacks rather than universal asynchronous completion guarantees,
local cleanup rather than remote logout proof, and no hard DNS cancellation.
Production operations still require trusted TLS and explicit authorization.

## v1.0.0 version alignment

The owner authorized official application and image version 1.0.0 rather than a
release envelope containing runtime 0.9.2. The application menu, new package
`application_version`, assessment/execution reports, installer and core image
defaults are aligned to 1.0.0. Schema remains 1.0.
Historical exported packages and qualification evidence are never rewritten.

Current version producers:

- [migration_export.py](../src/cc_vision_import/migration_export.py):
  `APPLICATION_VERSION = "1.0.0"`; reused by information and credential preparation.
- [migration_assessment.py](../src/cc_vision_import/migration_assessment.py) and
  [migration_execution.py](../src/cc_vision_import/migration_execution.py):
  report producer version 1.0.0.
- [install.sh](../install.sh): version, image name and build labels.
- [ccv-core.sh](../ccv-core.sh) and [compose.yaml](../compose.yaml): core image default.
- [migration_package.py](../src/cc_vision_import/migration_package.py):
  schema 1.0, which is not the application release version.

Existing images and historical packages retain their own genuine versions.
Do not mass-replace historical/experimental version strings.
Installation uses the committed release checkout matching the new image revision.
The old functional checkpoint remains unchanged and separately identifiable.

Pre-UI version-only validation at
`4229c44557aa51f5694d8d92d4e69f7088678faf`:
11/11 selected version/menu/package/assessment/execution/
credential/core-Compose/Dockerfile tests passed in 0.405 seconds, exit 0.
Native installer/launcher Bash syntax passed. Production files match the qualified
baseline except exactly six version substitutions; Python ASTs match after
masking the three producer-version constants. Migration/Scheduler schema remain 1.0.
The initial named-selector invocation from repository root failed module lookup;
executing the same selectors from tests corrected the runner setup. No application
defect was involved and the complete log retains both attempts.
No full regression or live migration qualification was repeated.

## Final interactive CLI refinement

- Professional versioned CCV CORE header, grouped 01-13 display labels and
  consistent prompts; accepted option values remain 1-13 without leading zeros.
- Explicit Source/Destination Device connection terminology, descriptive product
  names and offline backup/credential descriptions.
- Reusable ASCII operation sections, aligned file lists, inventory/status tables
  and report-location output; no colors, terminal clearing or new dependencies.
- Destination/component/candidate context at existing authorization gates;
  hidden passwords, default-deny confirmations, navigation and Scheduler
  activation/cardinality warnings are preserved.
- Migration engines, API/auth/TLS, package schema/integrity, report JSON,
  credential transformation, execution ordering and recovery remain unchanged.
  Docker changes consist solely of including the new presentation helper in
  the core COPY list; container security and historical workflows are untouched.

Focused final UI validation: **135/135 passed**, zero failures/errors/skips,
18.242 seconds, process exit 0. This covers related CLI, navigation, authorization,
security-warning and credential suites plus core packaging assertions; it is not
another full regression or live qualification. The first focused run had one
old-prompt presentation assertion/test-hook mismatch; both were updated while
preserving the pre-write confirmation timing assertion.
Isolated imports/noninteractive help for all 31 core COPY modules, native
installer/launcher syntax, exact guarded-function ASTs and report nonmutation/
JSON checks passed. Pylance reported no diagnostics in four changed modules;
credential_cli retains its existing unused COMPONENTS hint.
Actual synthetic renderer previews and the full external test log are recorded
in [PROGRESS.md](PROGRESS.md). They do not establish new laboratory evidence.

Historical UI-preparation gate (now satisfied by owner approval and reported
appliance installation): the pre-UI commit/distribution remains preserved.
The regenerated proposed source
distribution carries its own exact local revision and SHA-256 manifest.
**Owner appearance approval is required before image build, push, tagging or
publication.** The new image must use that approved source revision, not the
pre-UI commit or historical v0.9.2 image.

## Packaging preparation and final acceptance

The distribution inventory and provenance requirements are defined in
[INSTALLATION.md](INSTALLATION.md) and [RELEASE_BUILD.md](RELEASE_BUILD.md).
Preserve/reuse the existing 1.0.0 image built from the exact revision above;
do not repeat its build because guides changed. The package manifest must
record actual image ID/revision/base provenance and archive/checksum values,
not placeholders presented as verified facts.

Docker is unavailable on the workstation; appliance installation, isolated
runtime, SSH menu and export results are owner-reported, not locally executed.
The downloaded archive, provenance and revision reference independently match
all three owner-provided SHA-256 values. Image config digest and all seven
rootfs layer digests verify without Docker execution. See
[distribution evidence](RELEASE_DISTRIBUTION.md) for exact hashes, source
verification and publication identity. Application-information and normal-exit
transcripts were not downloaded, so no independent pass for those checks is
claimed. No external-host execution is fabricated. Final owner approval and
publication are complete, not an additional live migration cycle. The annotated
tag targets the built revision; evidence commit
09125395f3bd6fa52577cb688a6a3ae3ba0c2229 and later closure records are documentation
only. The shipped documentation snapshot remains the explicitly identified a97 revision.

No confirmed functional release-blocking defect is established by the accepted
offline or retained live results. Remaining closure decisions are scope/risk
acceptance, honest version policy, artifact provenance and deployment/retention/
publication authorization. See the [final owner checklist](RELEASE_READINESS.md#final-owner-release-acceptance-checklist).
