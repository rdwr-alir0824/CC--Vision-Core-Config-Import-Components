"""Generic LDAP object permission export and import."""

from copy import deepcopy
from dataclasses import dataclass

from .client import ApiClient, ClientError
from .files import load_json, save_json
from .transport import HttpMethod


LDAP_PATH = (
    "mgmt",
    "system",
    "config",
    "itemlist",
    "ldapobjectpermission",
)


class LdapError(ValueError):
    """Invalid or unsupported LDAP permission configuration."""


@dataclass(frozen=True)
class LdapResult:
    group: str
    status: str
    reason: str


def _required_text(value):
    if not isinstance(value, str) or not value.strip():
        raise LdapError("Missing or invalid LDAP identity field.")

    return value


def _records(data):
    if (
        not isinstance(data, list)
        or any(not isinstance(row, dict) for row in data)
    ):
        raise LdapError("Expected a list of LDAP permission objects.")

    return data


def build_payload(record):
    """Construct the supported LDAP create payload."""

    if not isinstance(record, dict):
        raise LdapError("Invalid LDAP permission object.")

    # Legacy exports may omit this field.
    # Preserve the original uploader's default.
    locking = record.get("requireDeviceLock", True)

    if type(locking) is not bool:
        raise LdapError("Missing or invalid Device locking setting.")

    policies = record.get("networkPolicies")
    roles = record.get("roleGroupPairList")

    if not isinstance(policies, list):
        raise LdapError("Missing or invalid network policies.")

    if not isinstance(roles, list):
        raise LdapError("Missing or invalid role associations.")

    associations = []

    for role in roles:
        if not isinstance(role, dict):
            raise LdapError("Invalid role association.")

        associations.append({
            "groupName": _required_text(role.get("groupName")),
            "roleName": _required_text(role.get("roleName")),
        })

    return {
        "objectClassName": _required_text(
            record.get("objectClassName")
        ),
        "attributeName": _required_text(
            record.get("attributeName")
        ),
        "attributeValue": _required_text(
            record.get("attributeValue")
        ),
        "requireDeviceLock": locking,
        "networkPolicies": deepcopy(policies),
        "roleGroupPairList": associations,
    }


def validate_permissions(data):
    """Validate all input records before any destination writes."""

    result = []
    seen = set()

    for record in _records(data):
        payload = build_payload(record)

        identity = payload["attributeValue"].casefold()

        if identity in seen:
            raise LdapError("Duplicate or ambiguous LDAP group.")

        seen.add(identity)
        result.append(payload)

    return result


def inspect_permissions(path):
    """Offline validation of a selected LDAP import file."""

    return len(validate_permissions(load_json(path)))


def _comparison_payload(record):
    """Normalize known optional null fields for comparison only."""
    from copy import deepcopy

    payload = deepcopy(build_payload(record))

    optional_fields = (
        "managedBy",
        "protectedObjectName",
        "rsIDSAsnFeedProfile",
        "rsIDSNewRulesProfileGeoFeed",
        "rsIDSNewRulesProfileTrafficFilters",
        "rsIDSWebDDoSProfile",
    )

    for policy in payload["networkPolicies"]:
        if isinstance(policy, dict):
            for field in optional_fields:
                if field in policy and policy[field] is None:
                    del policy[field]

    return payload


def _equivalent(first, second):
    left = _comparison_payload(first)
    right = _comparison_payload(second)

    def normalize(payload):
        payload["roleGroupPairList"].sort(
            key=lambda role: (
                role["groupName"],
                role["roleName"],
            )
        )

        return payload

    return normalize(left) == normalize(right)


def _existing(data):
    return {
        row["attributeValue"].casefold(): row
        for row in validate_permissions(data)
    }


def export_permissions(
    config,
    output_path,
    *,
    tls_exception_authorized=False,
    connection_factory=None,
    allow_live=False,
):
    """Export the native LDAP response without rewriting its fields."""

    with ApiClient(
        config,
        operations=((HttpMethod.GET, LDAP_PATH),),
        tls_exception_authorized=tls_exception_authorized,
        connection_factory=connection_factory,
        allow_live=allow_live,
    ) as client:
        records = _records(client.get(LDAP_PATH))

    save_json(output_path, records)

    return len(records)


def import_permissions(
    config,
    input_path,
    *,
    confirm=None,
    tls_exception_authorized=False,
    connection_factory=None,
    allow_live=False,
):
    """Create missing permissions without updating existing entries."""

    source = validate_permissions(load_json(input_path))

    if not source:
        return ()

    results = []

    with ApiClient(
        config,
        operations=(
            (HttpMethod.GET, LDAP_PATH),
            (HttpMethod.POST, LDAP_PATH),
        ),
        tls_exception_authorized=tls_exception_authorized,
        connection_factory=connection_factory,
        allow_live=allow_live,
    ) as client:

        existing = _existing(client.get(LDAP_PATH))

        planned = []
        pending = []

        for payload in source:
            group = payload["attributeValue"]
            identity = group.casefold()

            if identity not in existing:
                pending.append(payload)

                planned.append(LdapResult(
                    group, "CREATE", "missing"
                ))

            elif _equivalent(payload, existing[identity]):
                planned.append(LdapResult(
                    group, "SKIPPED", "already_exists"
                ))

            else:
                planned.append(LdapResult(
                    group, "CONFLICT", "different_permissions"
                ))

        if confirm is None or not confirm(tuple(planned)):
            return tuple(
                LdapResult(
                    row.group,
                    "CANCELLED",
                    "operator_cancelled",
                )
                if row.status == "CREATE"
                else row
                for row in planned
            )

        results.extend(
            row for row in planned
            if row.status != "CREATE"
        )

        for index, payload in enumerate(pending):
            group = payload["attributeValue"]

            try:
                client.post(
                    LDAP_PATH,
                    payload,
                    expect_json=False,
                )

                current = _existing(client.get(LDAP_PATH))

                actual = current.get(group.casefold())

                if actual is None or not _equivalent(
                    payload, actual
                ):
                    raise LdapError(
                        "Created permission could not be verified."
                    )

            except (ClientError, LdapError):
                results.append(LdapResult(
                    group,
                    "FAILED",
                    "write_or_readback_not_confirmed",
                ))

                results.extend(
                    LdapResult(
                        row["attributeValue"],
                        "NOT_ATTEMPTED",
                        "previous_write_unconfirmed",
                    )
                    for row in pending[index + 1:]
                )

                break

            results.append(LdapResult(
                group, "SUCCESS", "verified"
            ))

    return tuple(results)
