from collections import defaultdict

from .objects import _collect_tree
from .scheduler_schema import SchedulerError


TREE_PATH = ("mgmt", "system", "config", "tree")

IDENTITY_FIELDS = (
    "id", "name", "managementIp", "type",
)


def collect_devices(client):
    by_id = {}

    for tree in ("Physical", "Organization"):
        data, _, _ = _collect_tree(
            client,
            tree,
            include_access=False,
        )

        for device in data["devices"]:
            record = {
                field: device[field]
                for field in IDENTITY_FIELDS
            }

            identity = record["id"]

            if identity in by_id and by_id[identity] != record:
                raise SchedulerError(
                    "Inconsistent Device inventory."
                )

            by_id[identity] = record

    return list(by_id.values())


def index_devices(devices):
    result = defaultdict(list)
    seen = set()

    for device in devices:
        if not isinstance(device, dict) or any(
            not isinstance(device.get(key), str)
            or not device[key].strip()
            for key in IDENTITY_FIELDS
        ):
            raise SchedulerError("Invalid Device identity.")

        if device["id"] in seen:
            raise SchedulerError("Duplicate Device identity.")

        seen.add(device["id"])
        result[device["name"]].append(device)

    return dict(result)


def reference_issue(payload, destination, source=None):
    if payload.get("groupNames"):
        return "UNSUPPORTED", "group_mapping_not_qualified"

    for field in ("networkPolicies", "udfprofiles"):
        if payload.get(field) not in (None, []):
            return (
                "UNSUPPORTED",
                "policy_or_profile_mapping_not_qualified",
            )

    for ref in payload.get("devicesList", []):
        matches = destination.get(ref, [])

        if not matches:
            return "UNRESOLVED", "destination_device_missing"

        if len(matches) != 1:
            return "UNRESOLVED", "destination_device_ambiguous"

        if source is not None:
            original = source.get(ref, [])

            if not original:
                return "UNRESOLVED", "source_device_missing"

            if len(original) != 1:
                return "UNRESOLVED", "source_device_ambiguous"

            first = original[0]
            second = matches[0]

            for field, reason in (
                ("name", "device_name_mismatch"),
                ("managementIp", "device_management_ip_mismatch"),
                ("type", "device_type_mismatch"),
            ):
                if first[field] != second[field]:
                    return "CONFLICT", reason

    return None
