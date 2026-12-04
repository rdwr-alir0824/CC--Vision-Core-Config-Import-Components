"""Interactive integrated migration workflows."""

import os
import tempfile

from dataclasses import replace
from pathlib import Path

from .files import save_json, JsonFileError
from .presentation import product_name, section, table
from .migration_manifest import PackageError, valid_text

from .migration_package import (
    COMPONENTS,
    load_package,
    package_summary,
)

from .migration_export import (
    APPLICATION_VERSION,
    MigrationExportError,
    export_migration_package,
)

from .migration_assessment import (
    MigrationAssessmentError,
    assess_migration_package,
)

from .scheduler_compatibility import UNQUALIFIED_CARDINALITY

from .migration_execution import (
    MigrationExecutionError,
    execute_migration_package,
)


class MigrationCliError(ValueError):
    pass


def select_components(reader, output):
    output("Available migration components:")

    for index, component in enumerate(COMPONENTS, 1):
        output(f"{index}. {component}")

    value = reader(
        "Components [A=all, or comma-separated numbers]: "
    ).strip().lower()

    if value in ("", "a", "all"):
        return COMPONENTS

    if value == "q":
        return None

    try:
        indices = [
            int(item.strip()) - 1
            for item in value.split(",")
        ]

    except ValueError:
        raise MigrationCliError(
            "Invalid component selection."
        ) from None

    if (
        not indices
        or len(indices) != len(set(indices))
        or any(
            not 0 <= index < len(COMPONENTS)
            for index in indices
        )
    ):
        raise MigrationCliError(
            "Invalid or duplicate component selection."
        )

    return tuple(
        component
        for index, component in enumerate(COMPONENTS)
        if index in indices
    )


def version_input(reader, label):
    value = reader(
        f"{label} software version [unknown]: "
    ).strip() or None

    if value is not None and not valid_text(value):
        raise MigrationCliError("Invalid software version.")

    return value


def new_json_path(path_fn, value):
    path = path_fn(value)

    if path.suffix.lower() != ".json":
        raise MigrationCliError("A JSON filename is required.")

    if not path.parent.is_dir():
        raise MigrationCliError(
            "Output directory does not exist."
        )

    if os.path.lexists(path):
        raise MigrationCliError(
            "Output already exists. Choose a new filename."
        )

    return path


def report_path(reader, path_fn, package_path, mode):
    default = package_path.with_name(
        f"{package_path.stem}.{mode}.json"
    )

    value = reader(
        f"Report filename [{default}] (- to skip): "
    ).strip()

    if value == "-":
        return None

    return new_json_path(
        path_fn, value or str(default)
    )


def publish_report(path, report):
    """Publish a complete report without overwriting any file."""

    with tempfile.TemporaryDirectory(
        prefix=".ccv-report-",
        dir=path.parent,
    ) as directory:

        temporary = Path(directory) / "report.json"

        save_json(temporary, report)

        # Atomic publication, without replacement.
        os.link(temporary, path)


def save_report(output, path, report):
    section(output, "REPORT LOCATION")
    if path is None:
        output("Report file not requested.")
        return

    try:
        publish_report(path, report)

    except (OSError, JsonFileError, ValueError):
        output(
            "WARNING: Report could not be saved. "
            "The operation result above remains valid."
        )

        if report.get("format") == "ccv-core-execution":
            output(
                "Do not repeat migration merely to recover a report. "
                "Review destination state first."
            )

        return

    output(f"Report saved: {path}")


def show_package(output, package):
    summary = package_summary(package)

    section(output, "SELECTED SOURCE BACKUP PACKAGE", "Offline package inspection; no source Device connection.")
    output(f"Package ID: {summary['package_id']!r}")
    output(f"Source product: {product_name(summary['source_product'])}")
    output(f"Source software version: {summary['source_version']!r}")
    output(f"Created: {summary['created_at']!r}")
    output(f"Application version: {summary['application_version']!r}")
    output(f"Schema version: {summary['schema_version']!r}")
    output(f"SHA-256: {package['sha256']}")
    output("Package integrity: VERIFIED")

    section(output, "SOURCE INVENTORY")
    inventory = []
    for component, envelope in package["components"].items():
        data = envelope["data"]

        if component in ("physical", "organization"):
            inventory.extend((
                (component, "Sites", len(data["sites"])),
                (component, "Devices", len(data["devices"])),
            ))

        elif component == "ldap":
            inventory.append((component, "Permissions", len(data)))

        elif component == "scheduler":
            inventory.append((component, "Tasks", len(data["tasks"])))

    table(output, ("Component", "Object", "Count"), inventory)

    output(
        "Integrity verification is not a digital signature "
        "or proof of source authenticity."
    )


def show_rows(output, rows):
    table(output, ("Status", "Component / Object", "Name", "Diagnostic"), (
        (
            f"[{row['status']}]",
            f"{row['component']}/{row['object_type']}",
            repr(row["name"]),
            repr(row["reason"]),
        )
        for row in rows
    ))


def show_report(output, report, heading):
    section(output, heading)
    output(
        f"Destination product: "
        f"{product_name(report.get('destination_product'))}"
    )
    output(
        f"Destination Device: "
        f"{report.get('destination_origin')!r}"
    )
    output(
        f"Destination software version: "
        f"{report.get('destination_version')!r}"
    )
    output(f"Package SHA-256: {report['package_sha256']}")

    roots = report.get("destination_roots", {})
    if roots:
        section(output, "DESTINATION INVENTORY", "Discovered roots only; this report does not contain a full destination inventory.")
        table(output, ("Tree", "Root", "ID"), (
            (tree, repr(root["name"]), repr(root["id"]))
            for tree, root in roots.items()
        ))

    if report.get("phases"):
        section(output, "PHASE RESULTS")
        table(output, ("Component", "Status"), (
            (phase["component"], phase["status"])
            for phase in report["phases"]
        ))

    section(output, "COMPATIBILITY ASSESSMENT" if report.get("assessment_only") else "EXECUTION RESULTS")
    groups = (
        ("ELIGIBLE CREATION CANDIDATES", ("CREATE",)),
        ("EXISTING / SKIPPED OBJECTS", ("SKIPPED",)),
        ("EXCLUDED CANDIDATES", ("EXCLUDED", "UNSUPPORTED")),
        ("BLOCKED CANDIDATES", ("BLOCKED", "UNRESOLVED", "CONFLICT", "TYPE_CONFLICT", "REJECTED")),
    )
    grouped_statuses = {status for _, statuses in groups for status in statuses}
    for title, statuses in groups:
        rows = [row for row in report.get("results", []) if row["status"] in statuses]
        if rows:
            section(output, title)
            show_rows(output, rows)
    remaining = [row for row in report.get("results", []) if row["status"] not in grouped_statuses]
    if remaining:
        section(output, "OTHER ASSESSMENT RESULTS" if report.get("assessment_only") else "EXECUTION OUTCOMES")
        show_rows(output, remaining)

    section(output, "STATUS TOTALS")
    table(output, ("Status", "Count"), sorted(report.get("counts", {}).items()))

    if report.get("assessment_only"):
        output("Configuration writes requested: 0")
        output(
            "Assessment is advisory. "
            "Destination state must be revalidated."
        )

    if "status" in report:
        output(f"Migration status: {report['status']}")
        output(f"Migration reason: {report.get('reason')!r}")
        output("Automatic rollback: DISABLED")

        if report["status"] in ("STOPPED", "PARTIAL"):
            output(
                "Review incomplete or blocked objects "
                "before any subsequent migration."
            )


def connection_options(tls_authorized, factory, allow_live):
    return {
        "tls_exception_authorized": tls_authorized,
        "connection_factory": factory,
        "allow_live": allow_live,
    }


def export_menu(
    reader, password_reader, output, factory, allow_live,
    *,
    config_fn, path_fn, confirm_fn, review_fn,
):
    config, tls_authorized = config_fn(
        reader, password_reader, output, source=True
    )

    version = version_input(reader, "Source")

    selected = select_components(reader, output)

    if selected is None:
        output("Operation cancelled.")
        return

    filename = reader(
        "Migration package filename [migration_package.json]: "
    ).strip()

    if filename.lower() == "q":
        output("Operation cancelled.")
        return

    path = new_json_path(
        path_fn,
        filename or "migration_package.json",
    )

    section(output, "REVIEW MIGRATION EXPORT")

    review_fn(output, config)

    output("Components: " + ", ".join(selected))
    output(f"Source software version: {version!r}")
    output(f"Output package: {path}")
    output("Existing files will not be overwritten.")
    output(
        "WARNING: Packages may contain Device credentials, "
        "Scheduler credentials and sensitive configuration."
    )
    output("Packages are not encrypted by CCV Core.")

    if not confirm_fn(
        reader, "Authorize migration package export? [y/N]: "
    ):
        output("Operation cancelled.")
        return

    summary = export_migration_package(
        config,
        path,
        components=selected,
        source_version=version,
        **connection_options(
            tls_authorized, factory, allow_live
        ),
    )

    output("Migration package export: SUCCESS")
    output(f"Package ID: {summary['package_id']!r}")
    output(f"Output package: {path}")


def destination_config(
    reader, password_reader, output, config_fn
):
    product = reader(
        "Destination product: 1 APSolute Vision, 2 Cyber Controller: "
    ).strip()

    if product not in ("1", "2"):
        raise MigrationCliError(
            "Invalid destination product."
        )

    config, tls_authorized = config_fn(
        reader, password_reader, output, source=False
    )

    config = replace(
        config,
        product=(
            "vision" if product == "1"
            else "cyber-controller"
        ),
    )

    return config, tls_authorized


def migration_menu(
    reader, password_reader, output, factory, allow_live,
    *,
    execute,
    config_fn, path_fn, choose_file, confirm_fn, review_fn,
    navigation_exceptions,
):
    path = choose_file(reader, output)

    if path.suffix.lower() != ".json":
        raise MigrationCliError("Select a migration package JSON.")

    # Validate package before requesting controller credentials.
    package = load_package(path)

    show_package(output, package)

    config, tls_authorized = destination_config(
        reader, password_reader, output, config_fn
    )

    version = version_input(reader, "Destination")

    creator_policy = False

    if "scheduler" in package["components"]:
        output(
            "The destination may assign the authenticated "
            "API account as Scheduler task creator."
        )

        creator_policy = confirm_fn(
            reader,
            "Accept destination API account as task creator? [y/N]: ",
        )

    destination_report = report_path(
        reader,
        path_fn,
        path,
        "execution" if execute else "assessment",
    )

    section(output, "REVIEW MIGRATION PARAMETERS")

    review_fn(output, config)

    output(f"Selected source backup package: {path}")
    output(f"Destination software version: {version!r}")
    output(
        "Mode: Integrated import"
        if execute else "Mode: Read-only assessment"
    )

    output("Existing objects will not be intentionally overwritten.")
    output("Automatic rollback is not supported.")

    if not confirm_fn(
        reader,
        "Proceed to destination discovery? [y/N]: ",
    ):
        output("Operation cancelled.")
        return

    options = {
        **connection_options(
            tls_authorized, factory, allow_live
        ),
        "destination_version": version,
        "accept_creator_reassignment": creator_policy,
    }

    expected_hash = package["sha256"]

    def bound(report):
        return (
            report.get("package_sha256") == expected_hash
            and report.get("destination_origin") == config.origin
            and report.get("destination_product") == config.product
        )

    if not execute:
        report = assess_migration_package(
            config, path, **options
        )

        if not bound(report):
            raise MigrationCliError(
                "Assessment binding mismatch. No report published."
            )

        show_report(
            output, report,
            "MIGRATION COMPATIBILITY ASSESSMENT",
        )

        save_report(output, destination_report, report)
        return

    def confirm_initial(report):
        if not bound(report):
            output(
                "Package or destination binding changed. "
                "Import authorization declined."
            )
            return False

        show_report(
            output, report,
            "INITIAL MIGRATION ASSESSMENT",
        )

        output(
            "CREATE identifies an eligible candidate, "
            "not a guarantee of compatibility."
        )

        output(
            "Dependencies will be reassessed before each phase. "
            "Conflicting trees may stop the migration."
        )
        output(f"Destination Device to modify: {config.origin}")
        output(
            "Eligible CREATE candidates in this assessment: "
            + str(sum(row["status"] == "CREATE" for row in report.get("results", [])))
        )
        output("Enter declines authorization; :cancel or :back also declines.")

        try:
            return confirm_fn(
                reader,
                "Authorize this migration scope? [y/N]: ",
            )

        except navigation_exceptions:
            return False

    def choose_scheduler(candidates):
        section(output, "SELECT SCHEDULER CANDIDATES")

        default = []
        uncertain = set()

        for index, row in enumerate(candidates, 1):
            if row["reason"] == UNQUALIFIED_CARDINALITY:
                uncertain.add(index)
                label = "REVIEW - excluded by default"
            else:
                default.append(index)
                label = "Eligible"

            output(
                f"  {index:02d}. {row['name']!r} [{label}]"
            )

        output(
            "Unqualified cardinality does not establish "
            "a supported or unsupported task limit."
        )

        try:
            while True:
                value = reader(
                    "Selection [D=default, N=none, Q=cancel, "
                    "or comma-separated numbers]: "
                ).strip().lower()

                if value in ("", "d"):
                    indices = default
                    break

                if value == "n":
                    indices = []
                    break

                if value == "q":
                    return None

                try:
                    indices = [
                        int(item.strip())
                        for item in value.split(",")
                    ]
                except ValueError:
                    output("Invalid selection.")
                    continue

                if (
                    len(indices) != len(set(indices))
                    or any(
                        not 1 <= index <= len(candidates)
                        for index in indices
                    )
                ):
                    output("Invalid or duplicate selection.")
                    continue

                break

            overrides = uncertain.intersection(indices)

            if overrides:
                output(
                    "WARNING: Selected tasks include "
                    "unqualified cardinality candidates."
                )

                for index in sorted(overrides):
                    output(
                        f"  {candidates[index - 1]['name']!r}"
                    )

                if not confirm_fn(
                    reader,
                    "Explicitly authorize uncertain cardinality? [y/N]: ",
                ):
                    indices = [
                        index for index in indices
                        if index not in overrides
                    ]

            selected = set(indices)

            return tuple(
                row["identity"]
                for index, row in enumerate(candidates, 1)
                if index in selected
            )

        except navigation_exceptions:
            return None

    def confirm_phase(preview):
        component = preview["component"]

        section(output, f"REVIEW {component.upper()} PHASE")
        output(f"Destination Device to modify: {config.origin}")
        output(f"Component: {component}")
        output(f"Selected creation candidates: {len(preview['approved_candidates'])}")
        output("Enter declines authorization; :cancel or :back also declines.")

        root = preview.get("destination_root")

        if root:
            output(
                f"Destination root: {root['name']!r}; "
                f"ID={root['id']!r}"
            )

        output("Eligible candidates:")
        show_rows(output, preview["approved_candidates"])

        output("Excluded objects:")
        show_rows(output, preview["excluded"])

        try:
            if preview.get("ldap_role_policy_review_required"):
                output(
                    "LDAP role and network-policy associations "
                    "require manual destination validation."
                )
                output(
                    "Review the original LDAP package associations "
                    "against the destination configuration."
                )

                if not confirm_fn(
                    reader,
                    "Confirm LDAP roles and policies were validated? [y/N]: ",
                ):
                    return False

            if component == "scheduler":
                output(
                    "Enabled candidate tasks: "
                    + str(preview["enabled_scheduler_tasks"])
                )

                output(
                    "Verify task ownership, remote endpoints, "
                    "credentials and schedule compatibility."
                )

                output(
                    "WARNING: Enabled tasks may execute "
                    "immediately after creation."
                )

                if not confirm_fn(
                    reader,
                    "Authorize original Scheduler activation states? [y/N]: ",
                ):
                    return False

            return confirm_fn(
                reader,
                f"Authorize {component} phase creation? [y/N]: ",
            )

        except navigation_exceptions:
            return False

    report = execute_migration_package(
        config,
        path,
        confirm=confirm_initial,
        confirm_phase=confirm_phase,
        select_scheduler=choose_scheduler,
        **options,
    )

    show_report(
        output, report,
        "INTEGRATED MIGRATION RESULTS",
    )

    if not bound(report):
        output("Report binding mismatch. Report not saved.")
        return

    save_report(output, destination_report, report)


def inspect_menu(reader, output, choose_file):
    section(output, "LOCAL BACKUP INSPECTION")
    output("Inspection only. No controller access or file deletion.")

    path = choose_file(reader, output)

    if path.suffix.lower() != ".json":
        raise MigrationCliError("Select a migration package JSON.")

    package = load_package(path)

    show_package(output, package)


def application_info(output):
    section(output, "APPLICATION DETAILS")
    output(f"Application version: {APPLICATION_VERSION}")
    output("Migration package schema: 1.0")
    output("Supported product families: APSolute Vision and Cyber Controller")
    output("Components: " + ", ".join(COMPONENTS))
    output("Individual and integrated migration workflows.")
    output("Offline Device credential modification for both file formats.")
    output("Read-only compatibility assessment.")
    output("Explicit authorization before integrated creation.")
    output("Individual integrated Scheduler candidate selection.")
    output("Unqualified Scheduler cardinality excluded by default.")
    output("No automatic rollback.")
    output("Cross-version and live qualification remain required.")


def run(
    mode,
    reader, password_reader, output, factory, allow_live,
    *,
    config_fn, path_fn, choose_file, confirm_fn, review_fn,
    navigation_exceptions,
):
    try:
        if mode == "info":
            return application_info(output)

        if mode == "inspect":
            return inspect_menu(reader, output, choose_file)

        if mode == "export":
            return export_menu(
                reader, password_reader, output,
                factory, allow_live,
                config_fn=config_fn,
                path_fn=path_fn,
                confirm_fn=confirm_fn,
                review_fn=review_fn,
            )

        if mode not in ("assess", "execute"):
            raise MigrationCliError("Invalid migration operation.")

        return migration_menu(
            reader, password_reader, output,
            factory, allow_live,
            execute=mode == "execute",
            config_fn=config_fn,
            path_fn=path_fn,
            choose_file=choose_file,
            confirm_fn=confirm_fn,
            review_fn=review_fn,
            navigation_exceptions=navigation_exceptions,
        )

    except MigrationExportError as error:
        message = "Migration package export failed."

        if error.diagnostic:
            message += " " + error.diagnostic

        if error.diagnostic and (
            "tls_certificate_failure" in error.diagnostic
        ):
            message += (
                " Verify the controller certificate, "
                "address and trusted CA configuration."
            )

        raise MigrationCliError(message) from None

    except (
        PackageError,
        MigrationAssessmentError,
        MigrationExecutionError,
        JsonFileError,
    ):
        raise MigrationCliError(
            "Migration operation could not be completed. "
            "Check package integrity, controller access "
            "and selected configuration."
        ) from None
