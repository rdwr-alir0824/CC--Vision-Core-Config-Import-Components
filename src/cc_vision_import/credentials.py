"""Offline credential transformation for exported configurations."""

from copy import deepcopy
from dataclasses import dataclass, field


class CredentialError(ValueError):
    """Invalid credential transformation input."""


PROTOCOL_FIELDS = {
    "CLI": (
        "cliUsername",
        ("cliPassword",),
    ),
    "HTTP": (
        "httpUsername",
        ("httpPassword",),
    ),
    "HTTPS": (
        "httpsUsername",
        ("httpsPassword",),
    ),
    "SNMPv3": (
        "snmpV3Username",
        (
            "snmpV3AuthenticationPassword",
            "snmpV3PrivacyPassword",
        ),
    ),
}


@dataclass(frozen=True)
class CredentialRule:
    protocol: str
    old_username: str
    new_username: str
    passwords: tuple[str, ...] = field(repr=False)

    def __post_init__(self):
        if self.protocol not in PROTOCOL_FIELDS:
            raise CredentialError("Unsupported credential protocol.")

        for username in (
            self.old_username,
            self.new_username,
        ):
            if (
                not isinstance(username, str)
                or not username.strip()
            ):
                raise CredentialError("Invalid credential username.")

        expected = len(
            PROTOCOL_FIELDS[self.protocol][1]
        )

        if (
            not isinstance(self.passwords, tuple)
            or len(self.passwords) != expected
            or any(
                not isinstance(value, str)
                or not value
                for value in self.passwords
            )
        ):
            raise CredentialError(
                "Invalid or incomplete replacement credentials."
            )


@dataclass(frozen=True)
class CredentialChange:
    device_index: int
    device_name: str
    management_ip: str
    protocol: str
    old_username: str
    new_username: str


@dataclass
class CredentialResult:
    configuration: dict = field(repr=False)
    changes: tuple[CredentialChange, ...]
    unmatched_rules: tuple[tuple[str, str], ...]
    total_devices: int

    @property
    def changed_devices(self) -> int:
        return len({
            change.device_index
            for change in self.changes
        })

    @property
    def changed_protocols(self) -> int:
        return len(self.changes)


def _devices(configuration: dict) -> list:
    if not isinstance(configuration, dict):
        raise CredentialError(
            "Configuration must be a JSON object."
        )

    if (
        not isinstance(configuration.get("sites"), list)
        or not isinstance(configuration.get("devices"), list)
    ):
        raise CredentialError(
            "Configuration requires sites and devices lists."
        )

    for device in configuration["devices"]:
        if (
            not isinstance(device, dict)
            or not isinstance(
                device.get("deviceAccess"), dict
            )
        ):
            raise CredentialError(
                "Invalid Device access configuration."
            )

    return configuration["devices"]


def discover_usernames(configuration: dict) -> dict:
    """Return usernames and occurrence counts, never passwords."""

    devices = _devices(configuration)

    inventory = {
        protocol: {}
        for protocol in PROTOCOL_FIELDS
    }

    for device in devices:
        access = device["deviceAccess"]

        for protocol, fields in PROTOCOL_FIELDS.items():
            username = access.get(fields[0])

            if (
                isinstance(username, str)
                and username.strip()
            ):
                counts = inventory[protocol]
                counts[username] = counts.get(username, 0) + 1

    return {
        protocol: dict(sorted(counts.items()))
        for protocol, counts in inventory.items()
    }


def transform_credentials(
    configuration: dict,
    rules,
) -> CredentialResult:
    """Apply exact username mappings without modifying the input."""

    devices = _devices(configuration)

    mapping = {}

    for rule in rules:
        if not isinstance(rule, CredentialRule):
            raise CredentialError(
                "Invalid credential mapping."
            )

        key = (rule.protocol, rule.old_username)

        if key in mapping:
            raise CredentialError(
                "Duplicate credential mapping."
            )

        mapping[key] = rule

    updated = deepcopy(configuration)

    changes = []
    matched = set()

    for index, original in enumerate(devices):
        original_access = original["deviceAccess"]

        updated_access = (
            updated["devices"][index]["deviceAccess"]
        )

        for protocol, fields in PROTOCOL_FIELDS.items():
            username_field, password_fields = fields

            username = original_access.get(username_field)

            if not isinstance(username, str):
                continue

            key = (protocol, username)
            rule = mapping.get(key)

            if rule is None:
                continue

            matched.add(key)

            if any(
                name not in original_access
                for name in password_fields
            ):
                raise CredentialError(
                    "Matched Device has incomplete credential fields."
                )

            replacement = dict(zip(
                password_fields,
                rule.passwords,
            ))

            replacement[username_field] = (
                rule.new_username
            )

            if all(
                original_access.get(name) == value
                for name, value in replacement.items()
            ):
                continue

            updated_access.update(replacement)

            changes.append(CredentialChange(
                device_index=index,
                device_name=str(
                    original.get("name", "")
                ),
                management_ip=str(
                    original.get("managementIp", "")
                ),
                protocol=protocol,
                old_username=username,
                new_username=rule.new_username,
            ))

    return CredentialResult(
        configuration=updated,
        changes=tuple(changes),
        unmatched_rules=tuple(
            sorted(set(mapping) - matched)
        ),
        total_devices=len(devices),
    )


def load_ini_rules(path, kind: str) -> tuple[CredentialRule, ...]:
    """Load legacy-compatible credential mappings without exposing secrets."""

    import configparser
    from pathlib import Path

    formats = {
        "cli": (
            ("CLI", "HTTP", "HTTPS"),
            ("password",),
        ),
        "snmpv3": (
            ("SNMPv3",),
            ("auth-password", "privacy-password"),
        ),
    }

    if kind not in formats:
        raise CredentialError("Unsupported INI credential format.")

    protocols, password_keys = formats[kind]

    parser = configparser.ConfigParser(
        interpolation=None,
        strict=True,
        inline_comment_prefixes=None,
        allow_no_value=False,
        empty_lines_in_values=False,
    )

    try:
        with Path(path).open(
            "r", encoding="utf-8-sig"
        ) as handle:
            parser.read_file(
                handle, source="credential mapping"
            )

    except (
        OSError,
        UnicodeError,
        configparser.Error,
    ):
        raise CredentialError(
            "Cannot read credential INI file or invalid INI syntax."
        ) from None

    if parser.defaults():
        raise CredentialError(
            "Inherited DEFAULT credential values are unsupported."
        )

    if not parser.sections():
        raise CredentialError(
            "INI file contains no credential mappings."
        )

    required = {
        "old-user",
        "new-user",
        *password_keys,
    }

    rules = []
    seen = set()

    for section in parser.sections():
        values = dict(parser[section])

        if set(values) != required:
            raise CredentialError(
                "Credential mapping contains missing or unsupported fields."
            )

        if any(
            "\n" in value or "\r" in value
            for value in values.values()
        ):
            raise CredentialError(
                "Multiline credential values are unsupported."
            )

        old_username = values["old-user"]
        new_username = values["new-user"]

        passwords = tuple(
            values[key] for key in password_keys
        )

        for protocol in protocols:
            key = (protocol, old_username)

            if key in seen:
                raise CredentialError(
                    "Duplicate credential mapping in INI file."
                )

            rule = CredentialRule(
                protocol=protocol,
                old_username=old_username,
                new_username=new_username,
                passwords=passwords,
            )

            seen.add(key)
            rules.append(rule)

    return tuple(rules)
