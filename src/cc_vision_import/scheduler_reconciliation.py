"""Conservative Scheduler write reconciliation."""

import json

from .client import ClientError
from .transport import ErrorCategory
from .scheduler_schema import SchedulerError, native_records
from .scheduler_compatibility import task_index, KNOWN_FIELDS


SAFE_ERROR_CODES = {
    category.value for category in ErrorCategory
} | {
    "application_rejected",
    "authentication_rejected",
    "invalid_request",
    "invalid_request_data",
    "not_authenticated",
    "malformed_json_response",
}


def error_detail(error):
    code = error.code

    if not isinstance(code, str) or code not in SAFE_ERROR_CODES:
        code = "unclassified_api_error"

    status = error.status

    if type(status) is not int or not 100 <= status <= 599:
        status = "unknown"

    return (
        f"api={code};http={status};"
        f"indeterminate={str(bool(error.indeterminate)).lower()}"
    )


SAFE_RESULT_REASONS = {
    "verified",
    "verified_destination_creator",
    "already_exists",
    "already_exists_destination_creator",
    "different_configuration",
    "different_permissions",
    "operator_cancelled",
    "previous_operation_unconfirmed",
    "previous_write_unconfirmed",
    "write_or_readback_not_confirmed",
    "prewrite_discovery_not_confirmed",
    "prewrite_snapshot_not_confirmed",
    "post_not_confirmed",
    "post_rejection_readback_unconfirmed",
    "post_rejection_task_present",
    "post_rejection_inventory_changed",
    "post_rejection_inventory_unchanged_policy_unqualified",
    "qualified_task_rejection_inventory_unchanged",
    "readback_request_not_confirmed",
    "created_task_missing_from_readback",
    "readback_configuration_not_confirmed",
    "invalid_or_unqualified_structure",
    "unqualified_cardinality_not_authorized",
    "qualified_singleton_type_already_exists",
    "multiple_selected_singleton_candidates",
    "destination_device_missing",
}


def safe_result_reason(reason, fallback):
    """Retain recognized native diagnostic codes, never raw values."""

    if not isinstance(reason, str) or len(reason) > 4096:
        return fallback

    parts = reason.split(";")
    primary = parts[0]

    if primary.startswith("readback_configuration_difference:"):
        fields = primary.split(":", 1)[1].split(",")

        if not fields or any(
            field not in KNOWN_FIELDS
            and field != "unknown_configuration_field"
            for field in fields
        ):
            return fallback

    elif primary not in SAFE_RESULT_REASONS:
        return fallback

    if len(parts) == 1:
        return primary

    if len(parts) != 4:
        return fallback

    api, http, indeterminate = parts[1:]

    if not api.startswith("api="):
        return fallback

    code = api[4:]

    if code not in SAFE_ERROR_CODES | {"unclassified_api_error"}:
        return fallback

    if not http.startswith("http="):
        return fallback

    status = http[5:]

    if status != "unknown" and (
        len(status) != 3
        or not status.isascii()
        or not status.isdigit()
        or not 100 <= int(status) <= 599
    ):
        return fallback

    if indeterminate not in (
        "indeterminate=true",
        "indeterminate=false",
    ):
        return fallback

    return reason


def inventory_snapshot(index):
    # Keep object IDs and every configuration field.
    # Ignore only known volatile Scheduler state.
    volatile = {
        "taskStatus",
        "jobstatus",
        "previousFeedMd5",
    }

    data = {
        identity: {
            key: value
            for key, value in record.items()
            if key not in volatile
        }
        for identity, record in index.items()
    }

    try:
        return json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError):
        raise SchedulerError(
            "Invalid Scheduler reconciliation inventory."
        ) from None


def reconcile_post_error(
    client, path, before, identity, error, policy=None
):
    # Never continue after ambiguous transport outcomes,
    # authentication failures, server failures or timeouts.
    if (
        error.indeterminate is not False
        or error.code != "http_error"
        or error.status not in (400, 409, 422)
    ):
        return "FAILED", "post_not_confirmed"

    try:
        current = task_index(
            native_records(client.get(path))
        )

        after = inventory_snapshot(current)

    except (ClientError, SchedulerError):
        return (
            "FAILED",
            "post_rejection_readback_unconfirmed",
        )

    if identity in current:
        return (
            "FAILED",
            "post_rejection_task_present",
        )

    if before != after:
        return (
            "FAILED",
            "post_rejection_inventory_changed",
        )

    # An unchanged Scheduler inventory alone is not proof
    # that an arbitrary API error is safe to continue after.
    if (
        policy is None
        or error.status not in policy.rejection_http_statuses
    ):
        return (
            "FAILED",
            "post_rejection_inventory_unchanged_policy_unqualified",
        )

    return (
        "REJECTED",
        "qualified_task_rejection_inventory_unchanged",
    )
