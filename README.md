# CCV Core

CCV Core exports, prepares, assesses and imports configuration between Radware
APSolute Vision and Cyber Controller. It runs as an interactive Docker utility.

**Application/image:** 1.0.0. **Migration package schema:** 1.0.

[Official release and downloads](https://github.com/rdwr-alir0824/vision-cc-migrator/releases/tag/v1.0.0)

## Choose your deployment

| Model | Workflow |
|---|---|
| Appliance-local | Export on the source appliance; transfer protected packages when needed; assess and import on the destination appliance. |
| External utility server | Run on a dedicated Linux x86_64 Docker server/VM with approved HTTPS access to both controllers. Packages can remain on that server; neither appliance needs CCV Core installed. |

Appliance-local installation has retained qualification evidence. External
installation and live connectivity are **not yet qualified**.

## Install and start

1. Follow [team installation](docs/TEAM_INSTALLATION.md): obtain the published
   image and a clean checkout of the exact built revision, then verify integrity.
2. Run the existing installer against the loaded, approved image.
3. Start offline first; select **12** for application information and **0** to exit.
4. Use normal interactive startup only for explicitly authorized live operations.

```bash
# From the installed app directory, with the protected data path configured:
./ccv-core.sh --offline
# Authorized live session; individual operation consent remains required:
./ccv-core.sh
```

The supplementary `ccv-core-1.0.0-team-kit.zip` is a deployment kit for the
original application, not a new release or replacement for any published asset.
It is restricted to the owner-confirmed internal audience authorized to access
the repository history and original assets. Publication awaits the isolated
Linux installer preflight result and final owner approval.

## Migration workflow

Export source configuration, preserve the original package, prepare credentials
offline into a separate output, inspect package integrity, assess the destination,
then explicitly approve import and review verification reports.

See [team operations and troubleshooting](docs/TEAM_OPERATIONS.md).
Credentials can be plaintext inside protected packages: keep backups, incoming
files and reports outside Git, restrict access and use approved secure transfers.
TLS verification is enabled by default; offline startup has no network access.
There is no automatic overwrite, rollback or configuration-write retry.

## Compatibility

The retained live evidence is restricted to Vision 5.4.9 to Cyber Controller
10.15.0.2 on an existing destination. Clean creation, other version/direction
combinations and several post-import behavior checks remain deferred.
Read [release identity and limitations](docs/TEAM_RELEASE_SCOPE.md) before use.
