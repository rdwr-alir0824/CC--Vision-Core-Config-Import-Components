"""Integrated export using the existing CCV Core engines."""

import os
import tempfile

from pathlib import Path

from .client import ClientError
from .scheduler_reconciliation import SAFE_ERROR_CODES, error_detail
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


APPLICATION_VERSION = "0.9.2"


class MigrationExportError(ValueError):
    def __init__(self, message, *, diagnostic=None):
        super().__init__(message)
        self.diagnostic = diagnostic


def object_export_diagnostic(tree, result):
    """Describe an unsuccessful export without exposing payloads."""

    code = getattr(result, "error_code", None)
    step = getattr(result, "failed_step", None)

    safe_codes = SAFE_ERROR_CODES | {
        "local_cleanup_failed",
        "invalid_configuration",
        "invalid_configuration_or_tls_authorization",
        "invalid_credentials",
        "invalid_login_session",
        "invalid_session_state",
        "file_write_failed",
        "ambiguous_hierarchy_identity",
        "ambiguous_parent_identity",
        "missing_or_invalid_children",
        "unsupported_tree_node",
        "unsupported_device_children",
    }

    if not isinstance(code, str) or code not in safe_codes:
        code = "object_export_not_confirmed"

    safe_steps = {
        "authentication",
        "configuration",
        "hierarchy",
        "source_root",
        "source_root_name",
        "device_name",
        "device_type",
        "device_management_ip",
        "file_write",
        "session_cleanup",
    }

    if isinstance(step, str) and (
        step.startswith("device_access[")
        and step.endswith("]")
    ):
        step = "device_access"

    elif isinstance(step, str) and (
        step.startswith("site_name[")
        and step.endswith("]")
    ):
        step = "site_name"

    elif not isinstance(step, str) or step not in safe_steps:
        step = "object_export"

    return f"component={tree.lower()};stage={step};code={code}"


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
                ):
                    raise MigrationExportError(
                        "Object export was not confirmed."
                    )

                for tree in trees:
                    result = results[tree]

                    if (
                        result.status != "SUCCESS"
                        or result.cleanup_failed
                    ):
                        raise MigrationExportError(
                            "Object export was not confirmed.",
                            diagnostic=object_export_diagnostic(
                                tree, result
                            ),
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
    ) as error:
        # Never include controller response bodies, payloads,
        # credentials or arbitrary exception messages.
        detail = None

        if isinstance(error, ClientError):
            detail = f"component={phase};" + error_detail(error)

        elif isinstance(error, MigrationExportError):
            detail = error.diagnostic

        if detail is None:
            detail = f"component={phase};code=export_not_confirmed"

        raise MigrationExportError(
            f"Migration export failed during {phase}.",
            diagnostic=detail,
        ) from None

    return package_summary(package)
