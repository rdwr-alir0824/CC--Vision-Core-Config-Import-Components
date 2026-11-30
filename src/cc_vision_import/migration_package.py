"""Offline CCV Core configuration package management."""

import os
import tempfile

from copy import deepcopy
from pathlib import Path

from .files import (
    parse_json, serialize_json, save_json, JsonFileError,
)

from .migration_manifest import (
    PackageError, create_manifest, validate_manifest,
    sha256_json, valid_text,
)


PACKAGE_FORMAT = "ccv-core-migration"
SCHEMA_VERSION = "1.0"

DEFAULT_MAX_BYTES = 64 * 1024 * 1024

COMPONENTS = (
    "physical",
    "organization",
    "ldap",
    "scheduler",
)


def _check_limit(max_bytes):
    if type(max_bytes) is not int or max_bytes <= 0:
        raise PackageError("Invalid package size limit.")


def _check_json(data):
    try:
        serialize_json(data)

    except ValueError:
        raise PackageError(
            "Invalid package JSON data."
        ) from None


def _records(value):
    return isinstance(value, list) and all(
        isinstance(row, dict) for row in value
    )


def _validate_component(name, data):
    if name in ("physical", "organization"):
        if (
            not isinstance(data, dict)
            or not _records(data.get("sites"))
            or not _records(data.get("devices"))
        ):
            raise PackageError(
                "Invalid object tree component."
            )

    elif name == "ldap":
        if not _records(data):
            raise PackageError(
                "Invalid LDAP component."
            )

    elif name == "scheduler":
        if (
            not isinstance(data, dict)
            or data.get("format") != "ccv-core-scheduler"
            or data.get("schema_version") != "1.0"
            or not _records(data.get("tasks"))
        ):
            raise PackageError(
                "Invalid enhanced Scheduler component."
            )

        references = data.get("references")

        if (
            not isinstance(references, dict)
            or not _records(references.get("devices"))
        ):
            raise PackageError(
                "Invalid Scheduler reference inventory."
            )

    else:
        raise PackageError(
            "Unsupported migration component."
        )


def _validate_components(components):
    if (
        not isinstance(components, dict)
        or not components
        or not set(components).issubset(COMPONENTS)
    ):
        raise PackageError(
            "Invalid or unsupported package components."
        )


def create_package(
    components, *,
    source_product,
    source_version=None,
    application_version,
):
    _check_json(components)
    _validate_components(components)

    if not valid_text(application_version):
        raise PackageError("Invalid application version.")

    entries = {}

    for name in COMPONENTS:
        if name not in components:
            continue

        data = deepcopy(components[name])
        _validate_component(name, data)

        entries[name] = {
            "sha256": sha256_json(data),
            "data": data,
        }

    package = {
        "format": PACKAGE_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "application_version": application_version,
        "manifest": create_manifest(
            source_product, source_version
        ),
        "components": entries,
    }

    package["sha256"] = sha256_json(package)

    validate_package(package)

    return package


def validate_package(package):
    _check_json(package)

    if not isinstance(package, dict) or set(package) != {
        "format", "schema_version", "application_version",
        "manifest", "components", "sha256",
    }:
        raise PackageError("Invalid migration package.")

    if package["format"] != PACKAGE_FORMAT:
        raise PackageError("Unsupported package format.")

    if package["schema_version"] != SCHEMA_VERSION:
        raise PackageError("Unsupported package schema.")

    if not valid_text(package["application_version"]):
        raise PackageError("Invalid application version.")

    validate_manifest(package["manifest"])

    components = package["components"]
    _validate_components(components)

    for name, entry in components.items():
        if not isinstance(entry, dict) or set(entry) != {
            "data", "sha256",
        }:
            raise PackageError("Invalid component envelope.")

        _validate_component(name, entry["data"])

        if entry["sha256"] != sha256_json(entry["data"]):
            raise PackageError("Component integrity mismatch.")

    unsigned = {
        key: value for key, value in package.items()
        if key != "sha256"
    }

    if package["sha256"] != sha256_json(unsigned):
        raise PackageError("Package integrity mismatch.")


def save_package(
    path, package, *, max_bytes=DEFAULT_MAX_BYTES,
):
    _check_limit(max_bytes)
    validate_package(package)

    # Reuse the existing atomic JSON writer, then publish
    # with an exclusive link. Never replace an existing file.
    destination = Path(path)

    try:
        with tempfile.TemporaryDirectory(
            prefix=".ccv-package-",
            dir=destination.parent,
        ) as directory:

            temporary = Path(directory) / "package.json"

            save_json(temporary, package)

            if temporary.stat().st_size > max_bytes:
                raise PackageError(
                    "Migration package exceeds size limit."
                )

            os.link(temporary, destination)

    except FileExistsError:
        raise PackageError(
            "Destination package already exists."
        ) from None

    except (OSError, JsonFileError):
        raise PackageError(
            "Cannot save migration package securely."
        ) from None


def load_package(path, *, max_bytes=DEFAULT_MAX_BYTES):
    _check_limit(max_bytes)

    try:
        with Path(path).open("rb") as stream:
            content = stream.read(max_bytes + 1)

    except OSError:
        raise PackageError(
            "Cannot read migration package."
        ) from None

    if len(content) > max_bytes:
        raise PackageError(
            "Migration package exceeds size limit."
        )

    try:
        package = parse_json(content.decode("utf-8"))

    except (UnicodeError, ValueError):
        raise PackageError(
            "Invalid migration package JSON."
        ) from None

    validate_package(package)

    return package


def package_summary(package):
    validate_package(package)

    manifest = package["manifest"]

    return {
        "package_id": manifest["package_id"],
        "created_at": manifest["created_at"],
        "source_product": manifest["source"]["product"],
        "source_version": manifest["source"]["version"],
        "application_version": package["application_version"],
        "schema_version": package["schema_version"],
        "components": [
            name for name in COMPONENTS
            if name in package["components"]
        ],
        "integrity_verified": True,
    }
