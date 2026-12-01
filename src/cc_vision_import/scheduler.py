from collections import Counter

from .client import ApiClient, ClientError
from .scheduler_policies import policy_for
from .scheduler_reconciliation import (
    error_detail, inventory_snapshot, reconcile_post_error,
)
from .files import save_json
from .transport import HttpMethod

from .scheduler_schema import (
    SchedulerError, native_records, build_payload,
    equivalent, read_backup, select_records, enhanced_backup,
)
from .scheduler_references import (
    TREE_PATH, collect_devices, index_devices,
)
from .scheduler_compatibility import (
    SchedulerResult, task_index, assess_task,
    UNQUALIFIED_CARDINALITY,
)


SCHEDULER_PATH = (
    "mgmt", "system", "config", "itemlist", "scheduledtask",
)

READ_OPERATIONS = (
    (HttpMethod.GET, SCHEDULER_PATH),
    (HttpMethod.GET, (*TREE_PATH, "Physical")),
    (HttpMethod.GET, (*TREE_PATH, "Organization")),
)


def export_tasks(
    config, output_path, *,
    enhanced=False,
    source_version=None,
    select=None,
    tls_exception_authorized=False,
    connection_factory=None,
    allow_live=False,
):
    operations = (
        READ_OPERATIONS if enhanced
        else ((HttpMethod.GET, SCHEDULER_PATH),)
    )

    with ApiClient(
        config,
        operations=operations,
        tls_exception_authorized=tls_exception_authorized,
        connection_factory=connection_factory,
        allow_live=allow_live,
    ) as client:
        records = native_records(client.get(SCHEDULER_PATH))

        indices = select(records) if select else range(len(records))

        if indices is None:
            return None

        records = select_records(records, indices)

        if enhanced:
            data = enhanced_backup(
                records,
                collect_devices(client),
                config.product,
                source_version,
            )
        else:
            data = records

    save_json(output_path, data)

    return len(records)


from .scheduler_schema import difference_fields
from .scheduler_compatibility import KNOWN_FIELDS


def import_tasks(
    config, input_path, *,
    indices=None,
    assessment_only=True,
    accept_creator_reassignment=False,
    destination_version=None,
    confirm=None,
    cardinality_overrides=None,
    tls_exception_authorized=False,
    connection_factory=None,
    allow_live=False,
):
    destination_creator = (
        config.username
        if accept_creator_reassignment
        else None
    )

    records, source_devices = read_backup(input_path)
    records = select_records(records, indices)

    selected = task_index(records)

    # None preserves the existing individual Scheduler workflow.
    # Integrated execution always supplies an explicit authorization set.
    guarded_cardinality = cardinality_overrides is not None

    if guarded_cardinality:
        if (
            not isinstance(cardinality_overrides, (set, frozenset))
            or not cardinality_overrides.issubset(selected)
        ):
            raise SchedulerError("Invalid cardinality authorization.")

    if not selected:
        return ()

    policies = {
        key: policy_for(
            getattr(config, "product", None),
            destination_version,
            row.get("taskType"),
        )
        for key, row in selected.items()
    }

    source = (
        index_devices(source_devices)
        if source_devices is not None
        else None
    )

    operations = READ_OPERATIONS

    if not assessment_only:
        operations += ((HttpMethod.POST, SCHEDULER_PATH),)

    with ApiClient(
        config,
        operations=operations,
        tls_exception_authorized=tls_exception_authorized,
        connection_factory=connection_factory,
        allow_live=allow_live,
    ) as client:

        existing = task_index(
            native_records(client.get(SCHEDULER_PATH))
        )

        needs_devices = any(
            key not in existing and row.get("devicesList")
            for key, row in selected.items()
        )

        destination = (
            index_devices(collect_devices(client))
            if needs_devices else {}
        )

        plan = tuple(
            assess_task(
                row, existing, destination, source,
                destination_creator=destination_creator,
                policy=policies[row["name"].casefold()],
            )
            for row in records
        )

        # Detect competing singleton candidates before
        # authorizing any write. Do not select a winner.
        singleton_counts = Counter(
            selected[row.name.casefold()]["taskType"]
            for row in plan
            if row.status == "CREATE"
            and policies[row.name.casefold()] is not None
            and policies[row.name.casefold()].singleton
        )

        plan = tuple(
            SchedulerResult(
                row.name,
                "TYPE_CONFLICT",
                "multiple_selected_singleton_candidates",
            )
            if row.status == "CREATE"
            and policies[row.name.casefold()] is not None
            and policies[row.name.casefold()].singleton
            and singleton_counts[
                selected[row.name.casefold()]["taskType"]
            ] > 1
            else row
            for row in plan
        )

        if guarded_cardinality:
            plan = tuple(
                SchedulerResult(
                    row.name,
                    "TYPE_CONFLICT",
                    "unqualified_cardinality_not_authorized",
                )
                if row.status == "CREATE"
                and row.reason == UNQUALIFIED_CARDINALITY
                and row.name.casefold() not in cardinality_overrides
                else row
                for row in plan
            )

        if assessment_only:
            return plan

        pending = [
            selected[row.name.casefold()]
            for row in plan
            if row.status == "CREATE"
        ]

        if not pending:
            return plan

        if confirm is None or not confirm(plan):
            return tuple(
                SchedulerResult(
                    row.name, "CANCELLED", "operator_cancelled"
                )
                if row.status == "CREATE" else row
                for row in plan
            )

        results = [
            row for row in plan
            if row.status != "CREATE"
        ]

        # Only successful readback-confirmed creations from this
        # execution can satisfy the same-batch exception.
        created_this_run = set()

        for index, record in enumerate(pending):
            name = record["name"]
            identity = name.casefold()

            failure_reason = "prewrite_discovery_not_confirmed"

            try:
                current = task_index(
                    native_records(client.get(SCHEDULER_PATH))
                )

                check = assess_task(
                    record, current, destination, source,
                    destination_creator=destination_creator,
                    policy=policies[identity],
                )

                if check.status != "CREATE":
                    results.append(check)
                    continue

                if (
                    guarded_cardinality
                    and check.reason == UNQUALIFIED_CARDINALITY
                    and identity not in cardinality_overrides
                    and any(
                        key not in created_this_run
                        and task.get("taskType") == record["taskType"]
                        for key, task in current.items()
                    )
                ):
                    results.append(SchedulerResult(
                        name,
                        "TYPE_CONFLICT",
                        "unqualified_cardinality_not_authorized",
                    ))
                    continue

                payload = build_payload(record)

                failure_reason = "prewrite_snapshot_not_confirmed"
                before = inventory_snapshot(current)

                failure_reason = "post_not_confirmed"

                try:
                    client.post(
                        SCHEDULER_PATH,
                        payload,
                        expect_json=False,
                    )

                except ClientError as error:
                    status, failure_reason = reconcile_post_error(
                        client,
                        SCHEDULER_PATH,
                        before,
                        identity,
                        error,
                        policies[identity],
                    )

                    if status == "REJECTED":
                        results.append(SchedulerResult(
                            name,
                            status,
                            failure_reason + ";" + error_detail(error),
                        ))
                        continue

                    raise

                failure_reason = "readback_request_not_confirmed"

                current = task_index(
                    native_records(client.get(SCHEDULER_PATH))
                )

                actual = current.get(identity)

                if actual is None:
                    failure_reason = (
                        "created_task_missing_from_readback"
                    )

                    raise SchedulerError(
                        "Created task missing from readback."
                    )

                failure_reason = (
                    "readback_configuration_not_confirmed"
                )

                exact = equivalent(payload, actual)

                differences = difference_fields(
                    payload,
                    actual,
                    destination_creator=destination_creator,
                )

                if differences:
                    fields = sorted({
                        field if field in KNOWN_FIELDS
                        else "unknown_configuration_field"
                        for field in differences
                    })

                    failure_reason = (
                        "readback_configuration_difference:"
                        + ",".join(fields)
                    )

                    raise SchedulerError(
                        "Created task configuration differs."
                    )

                verified_reason = (
                    "verified" if exact
                    else "verified_destination_creator"
                )

            except (ClientError, SchedulerError) as error:
                if isinstance(error, ClientError):
                    failure_reason += ";" + error_detail(error)

                results.append(SchedulerResult(
                    name, "FAILED", failure_reason
                ))

                results.extend(
                    SchedulerResult(
                        row["name"],
                        "NOT_ATTEMPTED",
                        "previous_operation_unconfirmed",
                    )
                    for row in pending[index + 1:]
                )

                break

            created_this_run.add(identity)

            results.append(SchedulerResult(
                name, "SUCCESS", verified_reason
            ))

        return tuple(results)
