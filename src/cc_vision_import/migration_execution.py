"""Controlled migration execution using existing CCV Core engines."""

import tempfile

from collections import Counter
from copy import deepcopy
from pathlib import Path

from .files import save_json
from .objects import import_objects
from .ldap_permissions import import_permissions
from .scheduler import import_tasks
from .scheduler_reconciliation import safe_result_reason
from .scheduler_compatibility import UNQUALIFIED_CARDINALITY

from .migration_package import (
    COMPONENTS, DEFAULT_MAX_BYTES,
    load_package, save_package,
)

from .migration_assessment import (
    TREE_COMPONENTS, assess_migration_package,
)


APPLICATION_VERSION = "0.9.2"

CANDIDATES = {
    "CREATE", "DEPENDENCY_PENDING", "REVIEW_REQUIRED",
}

CONFIRMED = {"SUCCESS", "SKIPPED"}


class MigrationExecutionError(ValueError):
    pass


def row_key(row):
    return row["object_type"], row["identity"]


def component_rows(report, component):
    return [
        row for row in report["results"]
        if row["component"] == component
    ]


def row_index(rows):
    indexed = {row_key(row): row for row in rows}

    if len(indexed) != len(rows):
        raise MigrationExecutionError("Duplicate assessment identity.")

    return indexed


def execution_row(row, status, reason):
    return {
        **row,
        "assessment_status": row["status"],
        "status": status,
        "reason": reason,
    }


def plan_component(component, initial, fresh):
    before = row_index(initial)
    current = row_index(fresh)

    if set(before) != set(current):
        raise MigrationExecutionError("Assessment scope changed.")

    approved = []
    excluded = []

    for key, row in current.items():
        old = before[key]["status"]
        status = row["status"]

        if status == "SKIPPED":
            excluded.append(execution_row(
                row, "SKIPPED", "existing_match"
            ))

        elif old in CANDIDATES and (
            status == "CREATE"
            or component in TREE_COMPONENTS
            and status == "DEPENDENCY_PENDING"
            or component == "ldap"
            and status == "REVIEW_REQUIRED"
        ):
            approved.append(row)

        else:
            excluded.append(execution_row(
                row, "BLOCKED", "not_eligible_in_approved_scope"
            ))

    return approved, excluded


def select_scheduler_rows(candidates, selection=None):
    """Restrict execution to explicitly selected candidate identities."""

    indexed = {
        row["identity"]: row
        for row in candidates
    }

    if len(indexed) != len(candidates):
        raise MigrationExecutionError("Duplicate Scheduler candidate.")

    if selection is None:
        selected = {
            identity
            for identity, row in indexed.items()
            if row["reason"] != UNQUALIFIED_CARDINALITY
        }

    else:
        if not isinstance(selection, (list, tuple, set, frozenset)):
            raise MigrationExecutionError("Invalid Scheduler selection.")

        if any(not isinstance(item, str) for item in selection):
            raise MigrationExecutionError("Invalid Scheduler identity.")

        selected = set(selection)

        if (
            len(selected) != len(selection)
            or not selected.issubset(indexed)
        ):
            raise MigrationExecutionError(
                "Scheduler selection exceeds approved scope."
            )

    approved = []
    excluded = []

    for row in candidates:
        if row["identity"] in selected:
            approved.append(row)

        else:
            reason = (
                "unqualified_cardinality_excluded"
                if row["reason"] == UNQUALIFIED_CARDINALITY
                else "operator_excluded"
            )

            excluded.append(execution_row(
                row, "EXCLUDED", reason
            ))

    return approved, excluded


def verify_component_plan(plan, expected, field):
    identities = [
        getattr(row, field).casefold()
        for row in plan
    ]

    return (
        len(identities) == len(set(identities))
        and set(identities) == expected
        and all(
            row.status in ("CREATE", "SKIPPED")
            for row in plan
        )
    )


def normalize_results(component, native, expected):
    actual = {}

    for row in native:
        if component in TREE_COMPONENTS:
            key = row.object_type, row.source_id
        elif component == "ldap":
            key = "Permission", row.group.casefold()
        else:
            key = "Task", row.name.casefold()

        if key in actual or key not in expected:
            raise MigrationExecutionError("Unexpected result identity.")

        actual[key] = row

    results = []

    for key, row in expected.items():
        status = (
            actual[key].status
            if key in actual else "UNCONFIRMED"
        )

        if status not in {
            "SUCCESS", "SKIPPED", "FAILED", "CONFLICT",
            "CANCELLED", "NOT_ATTEMPTED", "REJECTED",
            "TYPE_CONFLICT", "UNSUPPORTED", "UNRESOLVED",
            "UNCONFIRMED",
        }:
            status = "UNCONFIRMED"

        fallback = "component_result_" + status.lower()

        reason = safe_result_reason(
            getattr(actual.get(key), "reason", None),
            fallback,
        )

        results.append(execution_row(
            row, status, reason
        ))

    return results


def execute_component(
    component, data, approved, fresh_rows, root,
    config, path, options, version, creator_policy,
):
    approved_keys = {row_key(row) for row in approved}
    expected = {row["identity"] for row in approved}

    if component in TREE_COMPONENTS:
        save_json(path, data)

        def confirm_root(summary):
            return (
                summary.destination_root_id == root["id"]
                and summary.destination_root_name == root["name"]
                and summary.source_root_id == data["source_root"]["id"]
                and summary.site_count == len(data["sites"])
                and summary.device_count == len(data["devices"])
            )

        native = import_objects(
            config,
            path,
            TREE_COMPONENTS[component],
            confirm_destination=confirm_root,
            approve_create=lambda kind, identity: (
                (kind, identity) in approved_keys
            ),
            **options,
        )

        rows = normalize_results(
            component, native.objects, row_index(fresh_rows)
        )

        complete = (
            native.status == "SUCCESS"
            and native.error_code is None
            and not native.cleanup_failed
            and all(row["status"] in CONFIRMED for row in rows)
        )

        return rows, complete

    if component == "ldap":
        save_json(path, [
            row for row in data
            if row["attributeValue"].casefold() in expected
        ])

        native = import_permissions(
            config,
            path,
            confirm=lambda plan: verify_component_plan(
                plan, expected, "group"
            ),
            **options,
        )

    else:
        save_json(path, data)

        indices = [
            index for index, task in enumerate(data["tasks"])
            if task["name"].casefold() in expected
        ]

        native = import_tasks(
            config,
            path,
            indices=indices,
            assessment_only=False,
            accept_creator_reassignment=creator_policy,
            destination_version=version,
            cardinality_overrides={
                row["identity"]
                for row in approved
                if row["reason"] == UNQUALIFIED_CARDINALITY
            },
            confirm=lambda plan: verify_component_plan(
                plan, expected, "name"
            ),
            **options,
        )

    rows = normalize_results(
        component, native, row_index(approved)
    )

    return rows, all(
        row["status"] in CONFIRMED for row in rows
    )


def execute_migration_package(
    config,
    input_path,
    *,
    confirm=None,
    confirm_phase=None,
    select_scheduler=None,
    destination_version=None,
    accept_creator_reassignment=False,
    tls_exception_authorized=False,
    connection_factory=None,
    allow_live=False,
    max_bytes=DEFAULT_MAX_BYTES,
):
    if not callable(confirm) or not callable(confirm_phase):
        raise MigrationExecutionError("Explicit authorization required.")

    options = {
        "tls_exception_authorized": tls_exception_authorized,
        "connection_factory": connection_factory,
        "allow_live": allow_live,
    }

    assessment_options = {
        **options,
        "destination_version": destination_version,
        "accept_creator_reassignment": accept_creator_reassignment,
        "max_bytes": max_bytes,
    }

    initial = None
    phases = []
    results = []
    stopped = False
    reason = None
    active = None
    dispatched = False

    try:
        package = load_package(input_path, max_bytes=max_bytes)

        selected = tuple(
            name for name in COMPONENTS
            if name in package["components"]
        )

        with tempfile.TemporaryDirectory(
            prefix=".ccv-execute-",
            dir=Path(input_path).parent,
        ) as directory:

            work = Path(directory)
            snapshot = work / "package.json"

            save_package(snapshot, package, max_bytes=max_bytes)

            initial = assess_migration_package(
                config, snapshot, **assessment_options
            )

            if initial["package_sha256"] != package["sha256"]:
                raise MigrationExecutionError("Package binding mismatch.")

            if confirm(deepcopy(initial)) is not True:
                stopped = True
                reason = "operator_cancelled"

            for component in selected:
                active = component
                dispatched = False

                original = component_rows(initial, component)

                if stopped:
                    phases.append({
                        "component": component,
                        "status": "NOT_ATTEMPTED",
                    })
                    results.extend(execution_row(
                        row, "NOT_ATTEMPTED", "migration_stopped"
                    ) for row in original)
                    continue

                fresh = assess_migration_package(
                    config, snapshot, **assessment_options
                )

                for key in (
                    "package_sha256",
                    "destination_origin",
                    "destination_product",
                    "destination_version",
                    "destination_roots",
                    "creator_reassignment_authorized",
                ):
                    if fresh[key] != initial[key]:
                        raise MigrationExecutionError(
                            "Destination or package binding changed."
                        )

                current = component_rows(fresh, component)

                approved, excluded = plan_component(
                    component, original, current
                )

                blocked = any(
                    row["status"] == "BLOCKED"
                    for row in excluded
                )

                if component in TREE_COMPONENTS and blocked:
                    phases.append({
                        "component": component,
                        "status": "BLOCKED",
                    })

                    results.extend(excluded)
                    results.extend(execution_row(
                        row, "NOT_ATTEMPTED", "tree_contains_conflicts"
                    ) for row in approved)

                    stopped = True
                    reason = "object_tree_blocked"
                    continue

                if not approved:
                    phases.append({
                        "component": component,
                        "status": "BLOCKED" if blocked else "SKIPPED",
                    })

                    results.extend(excluded)
                    continue

                if component == "scheduler":
                    selection = None

                    if select_scheduler is not None:
                        selection = select_scheduler(deepcopy(approved))

                        if selection is None:
                            phases.append({
                                "component": component,
                                "status": "CANCELLED",
                            })

                            results.extend(excluded)
                            results.extend(execution_row(
                                row, "CANCELLED",
                                "operator_declined_selection"
                            ) for row in approved)

                            stopped = True
                            reason = "operator_cancelled_phase"
                            continue

                    approved, omitted = select_scheduler_rows(
                        approved, selection
                    )

                    excluded.extend(omitted)

                    if not approved:
                        phases.append({
                            "component": component,
                            "status": "PARTIAL",
                        })

                        results.extend(excluded)
                        continue

                data = package["components"][component]["data"]

                root = (
                    fresh["destination_roots"][TREE_COMPONENTS[component]]
                    if component in TREE_COMPONENTS else None
                )

                enabled_tasks = 0

                if component == "scheduler":
                    names = {row["identity"] for row in approved}

                    enabled_tasks = sum(
                        task.get("isScheduled") is True
                        and task["name"].casefold() in names
                        for task in data["tasks"]
                    )

                preview = {
                    "component": component,
                    "destination_root": root,
                    "approved_candidates": approved,
                    "excluded": excluded,
                    "enabled_scheduler_tasks": enabled_tasks,
                    "creator_reassignment_authorized":
                        accept_creator_reassignment,
                    "ldap_role_policy_review_required": (
                        component == "ldap"
                        and any(
                            row["status"] == "REVIEW_REQUIRED"
                            for row in approved
                        )
                    ),
                }

                if confirm_phase(deepcopy(preview)) is not True:
                    phases.append({
                        "component": component,
                        "status": "CANCELLED",
                    })

                    results.extend(excluded)
                    results.extend(execution_row(
                        row, "CANCELLED", "operator_declined_phase"
                    ) for row in approved)

                    stopped = True
                    reason = "operator_cancelled_phase"
                    continue

                dispatched = True

                actual, complete = execute_component(
                    component, data, approved, current,
                    root, config, work / f"{component}.json",
                    options, destination_version,
                    accept_creator_reassignment,
                )

                if component not in TREE_COMPONENTS:
                    results.extend(excluded)

                results.extend(actual)

                phases.append({
                    "component": component,
                    "status": (
                        "FAILED" if not complete
                        else "PARTIAL" if (
                            blocked or any(
                                row["status"] == "EXCLUDED"
                                for row in excluded
                            )
                        )
                        else "SUCCESS"
                    ),
                })

                dispatched = False

                if not complete:
                    stopped = True
                    reason = "component_outcome_not_confirmed"

    except (Exception, KeyboardInterrupt):
        if initial is None:
            raise MigrationExecutionError("Migration preflight failed.") from None

        stopped = True

        reason = (
            "component_dispatch_outcome_unconfirmed"
            if dispatched
            else "execution_validation_or_cleanup_failed"
        )

        completed = {
            phase["component"] for phase in phases
        }

        for component in selected:
            if component in completed:
                continue

            status = (
                "UNCONFIRMED"
                if component == active and dispatched
                else "NOT_ATTEMPTED"
            )

            phases.append({
                "component": component,
                "status": status,
            })

            results.extend(execution_row(
                row, status, reason
            ) for row in component_rows(initial, component))

    counts = dict(Counter(row["status"] for row in results))

    status = (
        "CANCELLED" if reason == "operator_cancelled"
        else "STOPPED" if stopped
        else "PARTIAL" if (
            counts.get("BLOCKED") or counts.get("EXCLUDED")
        )
        else "SUCCESS"
    )

    return {
        "format": "ccv-core-execution",
        "schema_version": "1.0",
        "application_version": APPLICATION_VERSION,
        "package_sha256": initial["package_sha256"],
        "destination_product": initial["destination_product"],
        "destination_origin": initial["destination_origin"],
        "destination_version": destination_version,
        "status": status,
        "reason": reason,
        "automatic_rollback": False,
        "phases": phases,
        "counts": counts,
        "results": results,
    }
