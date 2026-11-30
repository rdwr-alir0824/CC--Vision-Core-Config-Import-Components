from copy import deepcopy
import json

from .files import load_json


class SchedulerError(ValueError):
    pass


RUNTIME_FIELDS = (
    "ormID",
    "taskStatus",
    "jobstatus",
    "previousFeedMd5",
)

FORMAT = "ccv-core-scheduler"
SCHEMA_VERSION = "1.0"


def native_records(data):
    if not isinstance(data, list) or any(
        not isinstance(row, dict) for row in data
    ):
        raise SchedulerError("Expected a list of Scheduler tasks.")
    return data


def build_payload(record):
    if not isinstance(record, dict):
        raise SchedulerError("Invalid Scheduler task.")

    for key in ("name", "taskType", "taskClass"):
        value = record.get(key)
        if not isinstance(value, str) or not value.strip():
            raise SchedulerError(f"Invalid Scheduler field: {key}")

    if type(record.get("isScheduled")) is not bool:
        raise SchedulerError("Invalid activation state.")

    schedule = record.get("time")
    if not isinstance(schedule, dict):
        raise SchedulerError("Invalid scheduling configuration.")

    if type(schedule.get("runAlways")) is not bool:
        raise SchedulerError("Invalid runAlways setting.")

    for key in ("devicesList", "groupNames"):
        values = record.get(key, [])
        if not isinstance(values, list) or any(
            not isinstance(value, str) or not value.strip()
            for value in values
        ):
            raise SchedulerError(f"Invalid association: {key}")

    payload = deepcopy(record)

    for field in RUNTIME_FIELDS:
        payload.pop(field, None)

    return payload


def _comparison_records(first, second, destination_creator=None):
    expected = build_payload(first)
    actual = build_payload(second)

    original_creator = expected.get("taskCreatorUserName")
    actual_creator = actual.get("taskCreatorUserName")

    if (
        isinstance(destination_creator, str)
        and destination_creator.strip()
        and isinstance(original_creator, str)
        and original_creator.strip()
        and actual_creator == destination_creator
    ):
        expected["taskCreatorUserName"] = destination_creator

    return expected, actual


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )


def difference_fields(first, second, *, destination_creator=None):
    expected, actual = _comparison_records(
        first, second, destination_creator
    )

    return tuple(
        key for key in sorted(expected.keys() | actual.keys())
        if key not in expected
        or key not in actual
        or _canonical(expected[key]) != _canonical(actual[key])
    )


def equivalent(first, second, *, destination_creator=None):
    expected, actual = _comparison_records(
        first, second, destination_creator
    )

    return _canonical(expected) == _canonical(actual)


def select_records(records, indices=None):
    if indices is None:
        return list(records)

    indices = tuple(indices)

    if len(indices) != len(set(indices)) or any(
        type(i) is not int or not 0 <= i < len(records)
        for i in indices
    ):
        raise SchedulerError("Invalid task selection.")

    return [records[i] for i in indices]


def read_backup(path):
    data = load_json(path)

    if isinstance(data, list):
        return native_records(data), None

    if not isinstance(data, dict):
        raise SchedulerError("Invalid Scheduler backup.")

    if (
        data.get("format") != FORMAT
        or data.get("schema_version") != SCHEMA_VERSION
    ):
        raise SchedulerError("Unsupported Scheduler backup format.")

    references = data.get("references")

    if not isinstance(references, dict):
        raise SchedulerError("Missing source reference inventory.")

    devices = references.get("devices")

    if not isinstance(devices, list):
        raise SchedulerError("Invalid source Device inventory.")

    return native_records(data.get("tasks")), devices


def enhanced_backup(tasks, devices, product, version=None):
    return {
        "format": FORMAT,
        "schema_version": SCHEMA_VERSION,
        "source": {
            "product": product,
            "version": version,
        },
        "references": {
            "devices": deepcopy(devices),
        },
        "tasks": deepcopy(tasks),
    }
