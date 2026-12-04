"""Interactive Scheduler export and migration workflow."""

from collections import Counter
from dataclasses import replace

from .scheduler import export_tasks, import_tasks
from .scheduler_schema import SchedulerError, read_backup
from .presentation import section, table


def _numbers(value, maximum):
    try:
        numbers = [
            int(item.strip()) - 1
            for item in value.split(",")
        ]
    except ValueError:
        raise SchedulerError("Invalid numeric selection.") from None

    if not numbers or len(numbers) != len(set(numbers)) or any(
        not 0 <= number < maximum for number in numbers
    ):
        raise SchedulerError("Invalid or duplicate selection.")

    return numbers


def choose_tasks(records, reader, output):
    if not records:
        output("No Scheduler tasks found.")
        return []

    section(output, "AVAILABLE SCHEDULER TASKS")

    for index, task in enumerate(records, 1):
        output(
            f"  {index:02d}. {task.get('name', '<unnamed>')!r} "
            f"| {task.get('taskType', '<unknown>')!r} "
            f"| Enabled={task.get('isScheduled') is True}"
        )

    output("\nA. Select all tasks")
    output("S. Select individual tasks")
    output("T. Select by task type")
    output("Q. Cancel")

    choice = reader("Selection [A]: ").strip().lower()

    if choice in ("", "a"):
        return list(range(len(records)))

    if choice == "q":
        return None

    if choice == "s":
        return _numbers(
            reader("Task numbers, separated by commas: "),
            len(records),
        )

    if choice == "t":
        types = sorted({
            task["taskType"]
            for task in records
            if isinstance(task.get("taskType"), str)
        })

        if not types:
            raise SchedulerError("No identifiable task types.")

        for index, kind in enumerate(types, 1):
            output(f"{index}. {kind!r}")

        selected = _numbers(
            reader("Task type numbers: "), len(types)
        )

        wanted = {types[index] for index in selected}

        return [
            index for index, task in enumerate(records)
            if task.get("taskType") in wanted
        ]

    raise SchedulerError("Invalid task selection.")


def show_results(output, results, heading):
    section(output, heading)
    table(output, ("Status", "Task", "Diagnostic"), (
        (f"[{row.status}]", repr(row.name), row.reason)
        for row in results
    ))

    counts = Counter(row.status for row in results)

    statuses = (
        "CREATE",
        "SUCCESS",
        "SKIPPED",
        "CONFLICT",
        "TYPE_CONFLICT",
        "REJECTED",
        "UNRESOLVED",
        "UNSUPPORTED",
        "FAILED",
        "CANCELLED",
        "NOT_ATTEMPTED",
    )
    table(output, ("Status", "Count"), ((status, counts[status]) for status in statuses))


def export_menu(
    reader, password_reader, output, factory, allow_live,
    *,
    config_fn, path_fn, confirm_fn, review_fn,
):
    config, tls_authorized = config_fn(
        reader, password_reader, output, source=True
    )

    enhanced = True

    version = reader(
        "Source software version [unknown]: "
    ).strip() or None

    default = "scheduler_migration.json"

    filename = reader(
        f"Scheduler output filename [{default}]: "
    ).strip()

    if filename.lower() == "q":
        output("Operation cancelled.")
        return

    path = path_fn(filename or default)

    if path.suffix.lower() != ".json":
        raise SchedulerError("A JSON filename is required.")

    section(output, "REVIEW SCHEDULER EXPORT")

    review_fn(output, config)

    output(f"Output: {path}")
    output(f"Format: {'Enhanced' if enhanced else 'Native'}")
    output(
        "WARNING: Scheduler exports may contain sensitive credentials."
    )

    if not confirm_fn(reader, "Proceed with discovery? [y/N]: "):
        output("Operation cancelled.")
        return

    if path.exists() and not confirm_fn(
        reader, f"Replace existing export {path}? [y/N]: "
    ):
        output("Operation cancelled.")
        return

    count = export_tasks(
        config,
        path,
        enhanced=enhanced,
        source_version=version,
        select=lambda records: choose_tasks(records, reader, output),
        tls_exception_authorized=tls_authorized,
        connection_factory=factory,
        allow_live=allow_live,
    )

    if count is None:
        output("Export cancelled. No output written.")
        return

    output(f"Scheduler export: SUCCESS; Tasks={count}")
    output(f"Output JSON: {path}")


def import_menu(
    reader, password_reader, output, factory, allow_live,
    *,
    config_fn, choose_file, confirm_fn, review_fn,
):
    path = choose_file(reader, output)

    if path.suffix.lower() != ".json":
        raise SchedulerError("A JSON filename is required.")

    records, source_devices = read_backup(path)

    output(f"Input: {path}")
    output(f"Available tasks: {len(records)}")

    indices = choose_tasks(records, reader, output)

    if not indices:
        output("No Scheduler tasks selected.")
        return

    product = reader(
        "Destination product: 1 APSolute Vision, 2 Cyber Controller: "
    ).strip()

    if product not in ("1", "2"):
        raise SchedulerError("Invalid destination product.")

    config, tls_authorized = config_fn(
        reader, password_reader, output, source=False
    )

    config = replace(
        config,
        product="vision" if product == "1" else "cyber-controller",
    )

    output("1. Compatibility assessment only")
    output("2. Import eligible tasks")

    mode = reader("Operation [1]: ").strip()

    if mode not in ("", "1", "2"):
        raise SchedulerError("Invalid operation.")

    assessment_only = mode != "2"

    section(output, "REVIEW SCHEDULER MIGRATION")

    review_fn(output, config)

    output(f"Selected tasks: {len(indices)}")
    output(
        "Mode: "
        + ("Assessment only" if assessment_only else "Import")
    )

    if source_devices is None:
        output(
            "WARNING: Native backup has no source Device inventory. "
            "Device references can only be checked by destination name."
        )

    output("Existing tasks will not be overwritten.")
    output("Unqualified references will not be rewritten.")
    output("Automatic rollback is not supported.")

    output(
        "The destination may assign the authenticated API account "
        "as task creator."
    )

    output(
        "Creator reassignment may affect task execution permissions."
    )

    destination_version = reader(
        "Destination software version [unknown]: "
    ).strip() or None

    accept_creator_reassignment = confirm_fn(
        reader,
        "Accept destination API account as task creator? [y/N]: ",
    )

    output(
        "Creator policy: "
        + (
            "Authorized destination API identity"
            if accept_creator_reassignment
            else "Strict original creator comparison"
        )
    )

    if not confirm_fn(
        reader, "Proceed to destination discovery? [y/N]: "
    ):
        output("Operation cancelled.")
        return

    def confirm_plan(plan):
        show_results(output, plan, "SCHEDULER IMPORT PLAN")

        creates = [
            row for row in plan if row.status == "CREATE"
        ]

        if not creates:
            return False

        enabled = {
            records[index].get("name")
            for index in indices
            if records[index].get("isScheduled") is True
        }

        active_count = sum(
            row.name in enabled for row in creates
        )

        output(f"Candidate tasks: {len(creates)}")
        output(f"Enabled candidate tasks: {active_count}")
        output(f"Destination Device to modify: {config.origin}")
        output("Component: Scheduler. Enter declines creation; :cancel cancels the operation.")
        output(
            "CREATE means eligible candidate, not guaranteed "
            "destination task-type compatibility."
        )
        output(
            "Verify task ownership, remote endpoints, credentials "
            "and schedule compatibility before proceeding."
        )
        output(
            "WARNING: Enabled tasks may execute after creation."
        )

        return confirm_fn(
            reader,
            "Authorize creation with original activation states? [y/N]: ",
        )

    try:
        results = import_tasks(
            config,
            path,
            indices=indices,
            assessment_only=assessment_only,
            accept_creator_reassignment=accept_creator_reassignment,
            destination_version=destination_version,
            confirm=None if assessment_only else confirm_plan,
            tls_exception_authorized=tls_authorized,
            connection_factory=factory,
            allow_live=allow_live,
        )

    except (KeyboardInterrupt, EOFError):
        if not assessment_only:
            output(
                "Import interrupted. Verify destination state "
                "before retrying."
            )
        raise

    show_results(
        output,
        results,
        "SCHEDULER COMPATIBILITY ASSESSMENT"
        if assessment_only else "SCHEDULER IMPORT RESULTS",
    )

    if assessment_only:
        output("Assessment completed. No task creation requested.")
