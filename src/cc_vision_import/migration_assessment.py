"""Read-only compatibility assessment for CCV Core packages."""

from collections import Counter
from dataclasses import dataclass, asdict, replace

from .client import ApiClient, ClientError
from .transport import HttpMethod

from .objects import (
    _TREE,
    _validate_import,
    _destination_rows,
    _find_destination,
    _site_paths,
    ImportError as ObjectImportError,
    ExportError,
)

from .ldap_permissions import (
    LDAP_PATH,
    LdapError,
    validate_permissions,
    _existing as ldap_existing,
    _equivalent as ldap_equivalent,
)

from .scheduler import SCHEDULER_PATH
from .scheduler_schema import SchedulerError, native_records
from .scheduler_compatibility import assess_task, task_index
from .scheduler_policies import policy_for
from .scheduler_references import (
    IDENTITY_FIELDS,
    index_devices,
)

from .migration_manifest import (
    PackageError, PRODUCTS, valid_text,
)

from .migration_package import (
    load_package,
    package_summary,
    DEFAULT_MAX_BYTES,
)


APPLICATION_VERSION = "0.9.0"

TREE_COMPONENTS = {
    "physical": "Physical",
    "organization": "Organization",
}


class MigrationAssessmentError(ValueError):
    pass


@dataclass(frozen=True)
class AssessmentRow:
    component: str
    object_type: str
    identity: str
    name: str
    status: str
    reason: str


def assess_tree(component, source, destination):
    root, sites, devices = source
    destination_root = destination[0]

    expected_paths = set(
        _site_paths(root, sites).values()
    )

    mapped = {
        root["id"]: destination_root["id"]
    }

    parent_status = {
        root["id"]: "SKIPPED"
    }

    rows = []
    candidates = []

    for kind, records in (
        ("Site", sites),
        ("Device", devices),
    ):
        for record in records:
            identity = record["id"]
            parent = record["parentOrmID"]

            if parent not in mapped:
                if parent_status.get(parent) in (
                    "CREATE",
                    "DEPENDENCY_PENDING",
                ):
                    status = "DEPENDENCY_PENDING"
                    reason = "parent_site_creation_required"

                    if kind == "Device" and any(
                        device["managementIp"]
                        == record["managementIp"]
                        for device in destination[2]
                    ):
                        status = "CONFLICT"
                        reason = "existing_device_parent_pending"

                else:
                    status = "UNRESOLVED"
                    reason = "parent_site_not_qualified"

            else:
                try:
                    match = _find_destination(
                        kind,
                        record,
                        mapped[parent],
                        destination,
                        expected_paths,
                    )

                    if match is None:
                        status = "CREATE"
                        reason = "destination_object_missing"

                    else:
                        status = "SKIPPED"
                        reason = (
                            "existing_site_identity_matches"
                            if kind == "Site"
                            else "existing_device_identity_matches"
                        )

                        if kind == "Site":
                            mapped[identity] = match["id"]

                except ObjectImportError as error:
                    status = "CONFLICT"
                    reason = error.code

            if kind == "Site":
                parent_status[identity] = status

            elif status in ("CREATE", "DEPENDENCY_PENDING"):
                candidates.append({
                    field: record[field]
                    for field in IDENTITY_FIELDS
                })

            rows.append(AssessmentRow(
                component,
                kind,
                identity,
                record["name"],
                status,
                reason,
            ))

    return rows, candidates


def destination_device_index(trees):
    by_id = {}

    for tree in trees.values():
        for record in tree[2]:
            identity = {
                field: record[field]
                for field in IDENTITY_FIELDS
            }

            key = identity["id"]

            if key in by_id and by_id[key] != identity:
                raise MigrationAssessmentError(
                    "Inconsistent destination Device inventory."
                )

            by_id[key] = identity

    return index_devices(list(by_id.values()))


def projected_device_index(destination, candidates):
    """Project only unique, nonconflicting candidate identities.

    Projected Devices are not actual destination objects and
    must never be used to construct live write payloads.
    """

    projected = {
        name: list(records)
        for name, records in destination.items()
    }

    names = Counter(
        row["name"] for row in candidates
    )

    addresses = Counter(
        row["managementIp"] for row in candidates
    )

    existing_addresses = {
        row["managementIp"]
        for records in destination.values()
        for row in records
    }

    for candidate in candidates:
        name = candidate["name"]
        address = candidate["managementIp"]

        if (
            names[name] == 1
            and addresses[address] == 1
            and name not in destination
            and address not in existing_addresses
        ):
            projected[name] = [dict(candidate)]

    return projected


def guard_cross_tree(rows, sources, trees):
    """Reject ambiguous cross-tree Device creation candidates."""

    records = {
        (component, device["id"]): device
        for component, (_, _, devices) in sources.items()
        for device in devices
    }

    names = Counter(row["name"] for row in records.values())
    addresses = Counter(
        row["managementIp"] for row in records.values()
    )

    actual = destination_device_index(trees)

    actual_addresses = {
        row["managementIp"]
        for devices in actual.values()
        for row in devices
    }

    checked = []
    candidates = []

    for row in rows:
        if (
            row.object_type == "Device"
            and row.status in ("CREATE", "DEPENDENCY_PENDING")
        ):
            device = records[(row.component, row.identity)]

            if (
                names[device["name"]] > 1
                or addresses[device["managementIp"]] > 1
                or device["name"] in actual
                or device["managementIp"] in actual_addresses
            ):
                row = replace(
                    row,
                    status="CONFLICT",
                    reason="cross_tree_device_identity_requires_review",
                )
            else:
                candidates.append({
                    field: device[field]
                    for field in IDENTITY_FIELDS
                })

        checked.append(row)

    return checked, candidates


def assess_ldap(source, destination):
    existing = ldap_existing(destination)
    rows = []

    for record in source:
        name = record["attributeValue"]
        identity = name.casefold()

        if identity in existing:
            if ldap_equivalent(record, existing[identity]):
                status = "SKIPPED"
                reason = "existing_permissions_match"

            else:
                status = "CONFLICT"
                reason = "different_permissions"

        elif (
            record.get("roleGroupPairList")
            or record.get("networkPolicies")
        ):
            status = "REVIEW_REQUIRED"
            reason = "destination_role_policy_validation_required"

        else:
            status = "CREATE"
            reason = "destination_permission_missing"

        rows.append(AssessmentRow(
            "ldap",
            "Permission",
            identity,
            name,
            status,
            reason,
        ))

    return rows


def assess_scheduler(
    tasks,
    source_devices,
    destination_tasks,
    destination_devices,
    projected_devices,
    *,
    product,
    version=None,
    destination_creator=None,
):
    existing = task_index(destination_tasks)
    selected = task_index(tasks)

    rows = []
    singleton_types = {}

    for identity, record in selected.items():
        policy = policy_for(
            product,
            version,
            record.get("taskType"),
        )

        result = assess_task(
            record,
            existing,
            destination_devices,
            source_devices,
            destination_creator=destination_creator,
            policy=policy,
        )

        status = result.status
        reason = result.reason

        # Only reconsider a missing Device reference.
        # Never hide a conflict or unsupported association.
        if (
            status == "UNRESOLVED"
            and reason == "destination_device_missing"
        ):
            projected = assess_task(
                record,
                existing,
                projected_devices,
                source_devices,
                destination_creator=destination_creator,
                policy=policy,
            )

            if projected.status == "CREATE":
                status = "DEPENDENCY_PENDING"
                reason = "planned_device_creation_required"

        if (
            status in ("CREATE", "DEPENDENCY_PENDING")
            and policy is not None
            and policy.singleton
        ):
            singleton_types[identity] = record["taskType"]

        rows.append(AssessmentRow(
            "scheduler",
            "Task",
            identity,
            result.name,
            status,
            reason,
        ))

    counts = Counter(singleton_types.values())

    return [
        replace(
            row,
            status="TYPE_CONFLICT",
            reason="multiple_selected_singleton_candidates",
        )
        if row.identity in singleton_types
        and counts[singleton_types[row.identity]] > 1
        else row
        for row in rows
    ]


def assess_migration_package(
    config,
    input_path,
    *,
    destination_version=None,
    accept_creator_reassignment=False,
    tls_exception_authorized=False,
    connection_factory=None,
    allow_live=False,
    max_bytes=DEFAULT_MAX_BYTES,
):
    product = getattr(config, "product", None)

    if not isinstance(product, str) or product not in PRODUCTS:
        raise MigrationAssessmentError(
            "Unsupported destination product."
        )

    if (
        destination_version is not None
        and not valid_text(destination_version)
    ):
        raise MigrationAssessmentError(
            "Invalid destination version."
        )

    if type(accept_creator_reassignment) is not bool:
        raise MigrationAssessmentError(
            "Invalid creator authorization policy."
        )

    phase = "package_validation"

    try:
        package = load_package(
            input_path,
            max_bytes=max_bytes,
        )

        components = {
            name: entry["data"]
            for name, entry
            in package["components"].items()
        }

        phase = "source_validation"

        sources = {
            name: _validate_import(data, None)
            for name, data in components.items()
            if name in TREE_COMPONENTS
        }

        ldap_source = (
            validate_permissions(components["ldap"])
            if "ldap" in components
            else None
        )

        scheduler_source = None
        scheduler_devices = None

        if "scheduler" in components:
            data = components["scheduler"]

            scheduler_source = native_records(data["tasks"])
            task_index(scheduler_source)

            scheduler_devices = index_devices(
                data["references"]["devices"]
            )

        required_trees = {
            TREE_COMPONENTS[name]
            for name in sources
        }

        if required_trees or scheduler_source is not None:
            required_trees.update(
                ("Physical", "Organization")
            )

        operations = [
            (HttpMethod.GET, (*_TREE, tree))
            for tree in sorted(required_trees)
        ]

        if ldap_source is not None:
            operations.append(
                (HttpMethod.GET, LDAP_PATH)
            )

        if scheduler_source is not None:
            operations.append(
                (HttpMethod.GET, SCHEDULER_PATH)
            )

        phase = "destination_discovery"

        rows = []
        candidates = []

        # No configuration write endpoints are authorized.
        with ApiClient(
            config,
            operations=tuple(operations),
            tls_exception_authorized=tls_exception_authorized,
            connection_factory=connection_factory,
            allow_live=allow_live,
        ) as client:

            trees = {
                tree: _destination_rows(client, tree)
                for tree in sorted(required_trees)
            }

            for name, tree in TREE_COMPONENTS.items():
                if name not in sources:
                    continue

                phase = name + "_assessment"

                result, planned = assess_tree(
                    name,
                    sources[name],
                    trees[tree],
                )

                rows.extend(result)
                candidates.extend(planned)

            if sources:
                rows, candidates = guard_cross_tree(
                    rows, sources, trees
                )

            if ldap_source is not None:
                phase = "ldap_assessment"

                rows.extend(assess_ldap(
                    ldap_source,
                    client.get(LDAP_PATH),
                ))

            if scheduler_source is not None:
                phase = "scheduler_assessment"

                destination_devices = (
                    destination_device_index(trees)
                )

                projected = projected_device_index(
                    destination_devices,
                    candidates,
                )

                rows.extend(assess_scheduler(
                    scheduler_source,
                    scheduler_devices,
                    native_records(
                        client.get(SCHEDULER_PATH)
                    ),
                    destination_devices,
                    projected,
                    product=product,
                    version=destination_version,
                    destination_creator=(
                        config.username
                        if accept_creator_reassignment
                        else None
                    ),
                ))

            phase = "session_cleanup"

    except (
        ClientError,
        ExportError,
        ObjectImportError,
        LdapError,
        SchedulerError,
        PackageError,
        MigrationAssessmentError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
    ):
        raise MigrationAssessmentError(
            f"Migration assessment failed during {phase}."
        ) from None

    return {
        "format": "ccv-core-assessment",
        "schema_version": "1.0",
        "application_version": APPLICATION_VERSION,
        "package": package_summary(package),
        "package_sha256": package["sha256"],
        "destination_product": product,
        "destination_version": destination_version,
        "destination_origin": getattr(config, "origin", None),
        "destination_roots": {
            tree: {
                "id": data[0]["id"],
                "name": data[0]["name"],
            }
            for tree, data in trees.items()
        },
        "assessment_only": True,
        "configuration_writes": 0,
        "requires_revalidation": True,
        "creator_reassignment_authorized":
            accept_creator_reassignment,
        "counts": dict(Counter(
            row.status for row in rows
        )),
        "results": [
            asdict(row) for row in rows
        ],
    }
