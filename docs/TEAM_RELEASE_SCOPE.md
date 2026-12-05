# Release identity, dependencies and limitations

[Overview](../README.md) | [Installation](TEAM_INSTALLATION.md) |
[Operations](TEAM_OPERATIONS.md)

## Immutable application identity

| Item | Value |
|---|---|
| Official release | [CCV Core v1.0.0](https://github.com/rdwr-alir0824/vision-cc-migrator/releases/tag/v1.0.0) |
| Application / Docker image | 1.0.0 / `ccv-core:1.0.0` |
| Package schema | 1.0 |
| Built application revision / v1.0.0 tag target | `2a7d0da9389311dec8d8934991cd8a6dcb14afb6` |
| Image ID | `sha256:2789e1fcb756113cf3d602674f02cd96aa39cc737e667a6ff5822c57c9694b4e` |
| Recorded approved Python base-image label | `sha256:1027b00b5e347f838a953a6788820eaa24d51a61a13570020011bb85b86ae598` |
| Published external-architecture documentation snapshot | `a97fa9c233d76ca3076f31d66a526e66ada6ddac` |

Newer team guides, publication records and security housekeeping are not the
revision from which the image was built. The team kit has its own identity,
metadata and checksum manifest and is pending separate owner publication review.
It does not replace the published image, tag or twelve original release assets.
The supplementary archive is `ccv-core-1.0.0-team-kit.zip`; its packaging identity
does not change application 1.0.0 or schema 1.0.

## Deployment dependencies

- The existing installer requires Linux x86_64, Bash, Git, Docker, `stat`,
  `realpath`, Dockerfile, an executable launcher and a clean Git checkout.
- The approved image must already be loaded. The installer otherwise has a source
  build path, which is not authorized by the team installation procedure.
- The validated minimal source view is 36 files: five support files plus the
  exact 31 core Docker COPY/import-closure files. The installation guide gives
  the complete allowlist, not an approximate directory selection.
- Four operator guides live outside `app/`; necessary Git metadata is additional
  to the 40 content files. The original proposed documentation selection included
  a post-build document absent at the pinned revision, so guides cannot be copied
  into that checkout.
- A raw 40-file extraction without Git metadata is **not** an installable package.
  Shallow partial/sparse Git was validated locally; actual Linux/Docker host
  preflight and external connectivity still require the destination environment.
- No host Python, Compose, historical entrypoint, tests or development trackers
  are needed for operation with the loaded image. All remain preserved in the
  engineering repository for maintenance.

## Retained evidence and deferred compatibility

The retained live-qualified migration pair is **Vision 5.4.9 to Cyber Controller
10.15.0.2, existing destination**. The evidence belongs to the preserved v0.9.2
functional baseline, not a newly repeated live run of the v1.0.0 image.
The owner reports v1.0.0 appliance installation, isolated runtime validation,
actual SSH menu rendering and distribution export passed. Downloaded archive,
provenance and revision checksums and static image identity were verified.

The accepted consolidated offline regression had 1,188 tests: 1,186 passed,
zero failures/errors, two environment skips, 781.533 seconds, exit 0.
It has not been repeated for this deployment-content work.

Still deferred, not passed:

- Clean destination and clean Site/Device/LDAP creation.
- Other Vision/older-CC directions, Vision 5.4.6 and CC-to-CC replication to a
  distinct destination.
- Device authentication, LDAP user/role access and actual migrated-job execution.
- Unqualified ERT/GEO/cardinality and live trusted-TLS scenarios.
- Installation and live connectivity on an external utility server; candidate
  Ubuntu 22.04/24.04 LTS hosts are not externally certified.

The retained run did not prove clean Physical/Organization/LDAP creation or
universal Scheduler support. ERT/GEO exclusions are not proof of universal
non-support; a blocked DefenseFlow case is not a universal unsupported claim.

## Operational boundaries and security

Verified TLS is the default; live actions require explicit authorization and
hidden password entry. The launcher preserves non-root 10001:10001 execution,
read-only root filesystem, dropped capabilities, no-new-privileges, protected
data mounts and offline network isolation. It mounts neither a Docker socket nor
unnecessary inbound ports and does not use privileged mode.

Packages may contain plaintext credentials. There is no automatic rollback,
write retry, durable execution journal or transactional snapshot. Concurrent
changes, bounded readbacks, asynchronous completion, remote logout proof and
hard DNS cancellation remain explicit limitations.

Historical Git/source/documentation assets retain a reviewed lab identifier;
current-file redactions do not erase those copies. No confirmed live credential
was found in the reviewed scope. This is a separate confidentiality/audience
decision, not proof that historical archives are suitable for broader customer
or public redistribution. For this closure, the owner confirmed that every
intended internal recipient is authorized to access the repository history and
original release assets. Distribution remains limited to that approved audience.
The minimal kit omits historical documentation blobs,
operational data and unrelated development material; it does not remediate the
original repository history or published assets.
