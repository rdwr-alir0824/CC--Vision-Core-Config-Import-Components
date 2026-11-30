"""Metadata and integrity services for CCV Core packages."""

import hashlib
import json

from datetime import datetime, timezone
from uuid import UUID, uuid4


class PackageError(ValueError):
    pass


PRODUCTS = frozenset({
    "vision",
    "cyber-controller",
})


def valid_text(value):
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value) <= 128
        and not any(ord(char) < 32 for char in value)
    )


def sha256_json(data):
    try:
        serialized = json.dumps(
            data,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )

        return hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()

    except (ValueError, TypeError, RecursionError):
        raise PackageError(
            "Cannot calculate package integrity."
        ) from None


def create_manifest(product, version=None):
    manifest = {
        "package_id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        ),
        "source": {
            "product": product,
            "version": version,
        },
    }

    validate_manifest(manifest)

    return manifest


def validate_manifest(manifest):
    if not isinstance(manifest, dict) or set(manifest) != {
        "package_id", "created_at", "source",
    }:
        raise PackageError("Invalid package manifest.")

    identity = manifest["package_id"]

    try:
        parsed = UUID(identity)

        if str(parsed) != identity or parsed.version != 4:
            raise ValueError

    except (ValueError, TypeError, AttributeError):
        raise PackageError(
            "Invalid package identity."
        ) from None

    timestamp = manifest["created_at"]

    try:
        parsed = datetime.fromisoformat(timestamp)

        if (
            parsed.utcoffset() is None
            or parsed.utcoffset().total_seconds() != 0
        ):
            raise ValueError

    except (ValueError, TypeError, OverflowError):
        raise PackageError(
            "Invalid package creation timestamp."
        ) from None

    source = manifest["source"]

    if not isinstance(source, dict) or set(source) != {
        "product", "version",
    }:
        raise PackageError("Invalid source metadata.")

    product = source["product"]
    version = source["version"]

    if not isinstance(product, str) or product not in PRODUCTS:
        raise PackageError("Unsupported source product.")

    if version is not None and not valid_text(version):
        raise PackageError("Invalid source version.")
