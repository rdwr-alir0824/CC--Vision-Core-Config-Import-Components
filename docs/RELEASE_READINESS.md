# CCV Core - Release Readiness

## Current release qualification - 2026-12-01

### Authoritative application baseline

- Application: CCV Core
- Version: 0.9.2
- Status: FUNCTIONALLY QUALIFIED FOR TESTED SCOPE
- Branch: develop/ccv-core
- Qualified revision: b63f07adc39ba6b70fab1eb7eb3792233ef15a4f
- Functional checkpoint: checkpoint/ccv-core-v092-functional
- Migration package schema: 1.0
- Development status: frozen pending final release qualification.

This section describes the current functional application.
Earlier experimental architecture and qualification records
retain their historical scope and must not be interpreted
as the current application implementation status.

### Architecture and deployment

CCV Core is an interactive containerized configuration
migration utility for APSolute Vision and Cyber Controller.

The production deployment design runs the utility locally
on each participating controller appliance. No external
utility server is required.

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

A consolidated full release regression remains pending.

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
| Vision 5.4.9 | CC 10.10.x | Earlier individual component evidence; final integrated qualification pending |
| Vision 5.4.9 | CC 10.12.x | Final integrated qualification pending |
| Vision 5.4.9 | CC 10.15.x | v0.9.2 qualified against existing destination; clean creation pending |
| CC 10.10.x | CC 10.15.x | Live integrated qualification pending |
| CC 10.12.x | CC 10.15.x | Live integrated qualification pending |
| CC 10.15.x | CC 10.15.x | Separate destination replication pending |

Version families are qualification targets, not vendor
certification of every patch release.

### Remaining release gates

- Consolidated offline release regression.
- Fresh clean-destination integrated creation.
- Remaining cross-version migration qualification.
- Cyber Controller-to-Cyber Controller replication.
- Actual Device authentication and LDAP access validation.
- Actual execution of migrated Scheduler jobs.
- ERT/GEO compatibility disposition.
- Verified TLS and trusted CA configuration.
- Appliance deployment approval and operational documentation.
- Final release acceptance and v1.0.0 publication.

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
