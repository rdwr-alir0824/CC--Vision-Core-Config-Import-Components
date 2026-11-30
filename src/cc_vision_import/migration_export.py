"""Integrated export using the existing CCV Core engines."""

import os
import tempfile

from pathlib import Path

from .client import ClientError
from .files import load_json, JsonFileError

from .objects import export_objects, ExportError
from .ldap_permissions import export_permissions, LdapError
from .scheduler import export_tasks
from .scheduler_schema import SchedulerError

from .migration_manifest import (
    PackageError, PRODUCTS, valid_text,
)

from .migration_package import (
    COMPONENTS,
    DEFAULT_MAX_BYTES,
    create_package,
    save_package,
    package_summary,
)


APPLICATION_VERSION = "0.9.0"


class MigrationExportError(ValueError):
    pass


def select_components(components=None):
    if components is None:
        return COMPONENTS

    if isinstance(components, (str, bytes)):
        raise MigrationExportError(
            "Invalid component selection."
        )

    try:
        selected = tuple(components)

    except TypeError:
        raise MigrationExportError(
            "Invalid component selection."
        ) from None

    if (
        not selected
        or any(
            not isinstance(name, str)
            or name not in COMPONENTS
            for name in selected
        )
        or len(set(selected)) != len(selected)
    ):
        raise MigrationExportError(
            "Invalid or duplicate component selection."
        )

    return tuple(
        name for name in COMPONENTS
        if name in selected
    )


def _read_component(path, max_bytes):
    try:
        if not path.is_file() or path.is_symlink():
            raise MigrationExportError(
                "Expected component export is missing or invalid."
            )

        if path.stat().st_size > max_bytes:
            raise MigrationExportError(
                "Component export exceeds size limit."
            )

        return load_json(path)

    except (OSError, JsonFileError):
        raise MigrationExportError(
            "Cannot load exported component."
        ) from None


def export_migration_package(
    config,
    output_path,
    *,
    components=None,
    source_version=None,
    tls_exception_authorized=False,
    connection_factory=None,
    allow_live=False,
    max_bytes=DEFAULT_MAX_BYTES,
):
    selected = select_components(components)

    product = getattr(config, "product", None)

    if not isinstance(product, str) or product not in PRODUCTS:
        raise MigrationExportError(
            "Unsupported source product."
        )

    if source_version is not None and not valid_text(source_version):
        raise MigrationExportError(
            "Invalid source version."
        )

    if type(max_bytes) is not int or max_bytes <= 0:
        raise MigrationExportError(
            "Invalid package size limit."
        )

    destination = Path(output_path)

    if destination.suffix.lower() != ".json":
        raise MigrationExportError(
            "Migration package must be a JSON file."
        )

    if not destination.parent.is_dir():
        raise MigrationExportError(
            "Package output directory does not exist."
        )

    if os.path.lexists(destination):
        raise MigrationExportError(
            "Destination package already exists."
        )

    options = {
        "tls_exception_authorized": tls_exception_authorized,
        "connection_factory": connection_factory,
        "allow_live": allow_live,
    }

    collected = {}
    phase = "initialization"

    try:
        # Keep temporary data in the package storage filesystem.
        # Avoid the container's limited /tmp allocation.
        with tempfile.TemporaryDirectory(
            prefix=".ccv-export-",
            dir=destination.parent,
        ) as directory:

            work = Path(directory)

            paths = {
                name: work / f"{name}.json"
                for name in selected
            }

            trees = {
                tree: paths[name]
                for tree, name in (
                    ("Physical", "physical"),
                    ("Organization", "organization"),
                )
                if name in selected
            }

            if trees:
                phase = "sites_and_devices"

                results = export_objects(
                    config,
                    trees,
                    **options,
                )

                if (
                    not isinstance(results, dict)
                    or set(results) != set(trees)
                    or any(
                        result.status != "SUCCESS"
                        or result.cleanup_failed
                        for result in results.values()
                    )
                ):
                    raise MigrationExportError(
                        "Object export was not confirmed."
                    )

                for name in ("physical", "organization"):
                    if name in selected:
                        collected[name] = _read_component(
                            paths[name],
                            max_bytes,
                        )

            if "ldap" in selected:
                phase = "ldap"

                export_permissions(
                    config,
                    paths["ldap"],
                    **options,
                )

                collected["ldap"] = _read_component(
                    paths["ldap"],
                    max_bytes,
                )

            if "scheduler" in selected:
                phase = "scheduler"

                result = export_tasks(
                    config,
                    paths["scheduler"],
                    enhanced=True,
                    source_version=source_version,
                    **options,
                )

                if result is None:
                    raise MigrationExportError(
                        "Scheduler export did not complete."
                    )

                collected["scheduler"] = _read_component(
                    paths["scheduler"],
                    max_bytes,
                )

            phase = "component_validation"

            if set(collected) != set(selected):
                raise MigrationExportError(
                    "Incomplete migration export."
                )

            package = create_package(
                collected,
                source_product=product,
                source_version=source_version,
                application_version=APPLICATION_VERSION,
            )

            phase = "temporary_cleanup"

        # Publication happens only after successful collection,
        # package validation and temporary directory cleanup.
        phase = "package_publication"

        save_package(
            destination,
            package,
            max_bytes=max_bytes,
        )

    except KeyboardInterrupt:
        raise

    except (
        ClientError,
        ExportError,
        LdapError,
        SchedulerError,
        PackageError,
        MigrationExportError,
        JsonFileError,
        OSError,
        ValueError,
    ):
        # Never include controller response bodies, payloads,
        # credentials or arbitrary exception messages.
        raise MigrationExportError(
            f"Migration export failed during {phase}."
        ) from None

    return package_summary(package)
