from dataclasses import dataclass

from .scheduler_schema import (
    SchedulerError, build_payload, equivalent,
)
from .scheduler_references import reference_issue


UNQUALIFIED_CARDINALITY = (
    "candidate_same_type_present_cardinality_unqualified"
)


@dataclass(frozen=True)
class SchedulerResult:
    name: str
    status: str
    reason: str


# Configuration fields observed across Vision and CC.
# These are not a whitelist of task types or product versions.
KNOWN_FIELDS = {
    "name", "taskType", "taskClass", "taskSubType",
    "description", "taskCreatorUserName",
    "isScheduled", "time", "daysCollection",
    "devicesList", "groupNames",
    "allowDuringAttack", "requireDeviceLock",
    "backupDestination", "downloadAction",
    "additionalParams", "parameters",
    "networkPolicies", "udfprofiles",
    "remoteServerSettings", "targetType",
    "udfFeedAction", "udfManualEntries",
}

KNOWN_SECTIONS = {
    "time": {
        "frequency", "hour", "minute", "minutes", "second",
        "runAlways", "timeZoneGMT", "daysCollection",
    },
    "additionalParams": {
        "confPassPhrase", "transportProtocol",
    },
    "remoteServerSettings": {
        "delimiter", "dnsAddress", "domains",
        "hostAddress", "hostPath", "targetType",
        "userPassword", "username",
    },
    "udfManualEntries": {"include"},
}


def configuration_issue(payload):
    if set(payload) - KNOWN_FIELDS:
        return "unqualified_configuration_fields"

    if payload.get("parameters") not in (None, {}):
        return "unqualified_task_parameters"

    for section, allowed in KNOWN_SECTIONS.items():
        if section not in payload:
            continue

        data = payload[section]

        if not isinstance(data, dict):
            return "invalid_configuration_section"

        if set(data) - allowed:
            return "unqualified_nested_configuration"

        for key, value in data.items():
            if isinstance(value, dict):
                return "unqualified_nested_configuration"

            if isinstance(value, list):
                if not (
                    section == "time"
                    and key == "daysCollection"
                    and all(isinstance(item, str) for item in value)
                ):
                    return "unqualified_nested_configuration"

    for key in (
        "name", "taskType", "taskClass", "taskSubType",
        "description", "taskCreatorUserName",
        "backupDestination", "downloadAction", "targetType",
        "udfFeedAction",
    ):
        if key in payload and not isinstance(payload[key], str):
            return "unqualified_configuration_value"

    for key in ("allowDuringAttack", "requireDeviceLock"):
        if key in payload and type(payload[key]) is not bool:
            return "unqualified_configuration_value"

    if "daysCollection" in payload:
        days = payload["daysCollection"]

        if not isinstance(days, list) or any(
            not isinstance(day, str) for day in days
        ):
            return "invalid_days_collection"

    return None


def task_index(records):
    result = {}

    for row in records:
        name = row.get("name")

        if not isinstance(name, str) or not name.strip():
            raise SchedulerError("Missing Scheduler task identity.")

        identity = name.casefold()

        if identity in result:
            raise SchedulerError("Ambiguous Scheduler task identity.")

        result[identity] = row

    return result


def assess_task(
    record, existing, destination, source=None,
    *, destination_creator=None, policy=None,
):
    name = record["name"]

    try:
        payload = build_payload(record)
    except SchedulerError:
        return SchedulerResult(
            name,
            "UNSUPPORTED",
            "invalid_or_unqualified_structure",
        )

    identity = name.casefold()

    if identity in existing:
        try:
            exact = equivalent(payload, existing[identity])

            matches = exact or equivalent(
                payload,
                existing[identity],
                destination_creator=destination_creator,
            )

        except SchedulerError:
            exact = False
            matches = False

        if matches:
            return SchedulerResult(
                name,
                "SKIPPED",
                "already_exists" if exact
                else "already_exists_destination_creator",
            )

        return SchedulerResult(
            name, "CONFLICT", "different_configuration"
        )

    issue = configuration_issue(payload)

    if issue:
        return SchedulerResult(name, "UNSUPPORTED", issue)

    same_type = any(
        row.get("taskType") == payload["taskType"]
        for row in existing.values()
    )

    if policy is not None and policy.singleton and same_type:
        return SchedulerResult(
            name,
            "TYPE_CONFLICT",
            "qualified_singleton_type_already_exists",
        )

    issue = reference_issue(payload, destination, source)

    if issue:
        return SchedulerResult(name, issue[0], issue[1])

    reason = "candidate_requires_operator_approval"

    if same_type and policy is None:
        reason = UNQUALIFIED_CARDINALITY

    return SchedulerResult(name, "CREATE", reason)
