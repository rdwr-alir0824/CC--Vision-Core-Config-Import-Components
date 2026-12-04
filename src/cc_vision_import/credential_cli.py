"""Interactive offline credential modification."""

import os
import tempfile
from pathlib import Path
from dataclasses import dataclass, field

from .credentials import (
    CredentialError,
    CredentialRule,
    discover_usernames,
    load_ini_rules,
    transform_credentials,
)
from .files import (
    load_json, serialize_json, parse_json, JsonFileError,
)
from .migration_manifest import PackageError
from .migration_package import (
    COMPONENTS,
    PACKAGE_FORMAT,
    DEFAULT_MAX_BYTES,
    create_package,
    validate_package,
    save_package,
)
from .migration_export import APPLICATION_VERSION
from .presentation import numbered_files, section
from .objects import inspect_import, _validate_import


MENU = """===== OFFLINE DEVICE CREDENTIAL PREPARATION =====

1. Review existing usernames
2. Add interactive credential mapping
3. Load CLI/HTTP/HTTPS mappings from INI
4. Load SNMPv3 mappings from INI
5. Review or remove mappings
6. Preview and save modified JSON
7. Return to main menu"""


def _number(reader, prompt, count):
    value = reader(prompt).strip()

    selections = {
        str(index): index - 1
        for index in range(1, count + 1)
    }

    if value not in selections:
        raise CredentialError("Invalid selection.")

    return selections[value]


def _show_inventory(inventory, output):
    section(output, "EXISTING USERNAMES")

    for protocol, usernames in inventory.items():
        output(protocol + ":")

        if not usernames:
            output("  No usernames configured.")

        for username, count in usernames.items():
            output(f"  {username!r}: {count} Device(s)")


def _interactive_rules(inventory, reader, password_reader, output):
    protocols = (
        ("CLI",),
        ("HTTP",),
        ("HTTPS",),
        ("SNMPv3",),
        ("CLI", "HTTP", "HTTPS"),
    )

    output("1. CLI")
    output("2. HTTP")
    output("3. HTTPS")
    output("4. SNMPv3")
    output("5. CLI / HTTP / HTTPS")

    selected = protocols[
        _number(reader, "Select protocol: ", len(protocols))
    ]

    usernames = sorted({
        username
        for protocol in selected
        for username in inventory[protocol]
    })

    if not usernames:
        raise CredentialError(
            "No existing usernames for the selected protocols."
        )

    for index, username in enumerate(usernames, 1):
        counts = ", ".join(
            f"{protocol}={inventory[protocol].get(username, 0)}"
            for protocol in selected
        )

        output(f"{index}. {username!r} ({counts})")

    old_username = usernames[
        _number(reader, "Select existing username: ", len(usernames))
    ]

    new_username = reader(
        f"New username [{old_username!r}]: "
    ).strip() or old_username

    if selected == ("SNMPv3",):
        passwords = (
            password_reader("New authentication password: "),
            password_reader("New privacy password: "),
        )
    else:
        passwords = (
            password_reader("New password: "),
        )

    return tuple(
        CredentialRule(
            protocol,
            old_username,
            new_username,
            passwords,
        )
        for protocol in selected
    )


def _choose_ini(reader, output):
    files = sorted(
        (
            path for path in Path.cwd().iterdir()
            if path.suffix.lower() == ".ini"
            and not path.is_symlink()
            and path.is_file()
        ),
        key=lambda path: (path.name.casefold(), path.name),
    )

    section(output, "AVAILABLE INI FILES")
    numbered_files(output, [path.name for path in files])

    if not files:
        output("No INI files in the current directory.")
    output(":back returns to the credential menu; :cancel returns to the main menu.")

    choice = reader(
        "Select file number or enter INI filename: "
    ).strip()

    if not choice:
        raise CredentialError("An INI filename is required.")

    if choice.isdecimal():
        selections = {
            str(index): path
            for index, path in enumerate(files, 1)
        }

        if choice not in selections:
            raise CredentialError("Invalid INI file selection.")

        return selections[choice]

    path = Path(choice).expanduser()

    if (
        path.suffix.lower() != ".ini"
        or path.is_symlink()
        or not path.is_file()
    ):
        raise CredentialError("Select an existing INI file.")

    return path.resolve()


def _add_rules(rules, additions):
    combined = [*rules, *additions]

    keys = [
        (rule.protocol, rule.old_username)
        for rule in combined
    ]

    if len(set(keys)) != len(keys):
        raise CredentialError(
            "Duplicate mapping. Remove the existing mapping first."
        )

    return combined


def _review_rules(rules, reader, output):
    if not rules:
        output("No credential mappings configured.")
        return rules

    section(output, "CONFIGURED MAPPINGS")

    for index, rule in enumerate(rules, 1):
        output(
            f"{index}. {rule.protocol}: "
            f"{rule.old_username!r} -> {rule.new_username!r}"
            " [credentials configured]"
        )

    choice = reader(
        "Enter mapping number to remove, or Enter to return: "
    ).strip()

    if not choice:
        return rules

    selections = {
        str(index): index - 1
        for index in range(1, len(rules) + 1)
    }

    if choice not in selections:
        raise CredentialError("Invalid mapping selection.")

    if reader("Remove selected mapping? [y/N]: ").strip().lower() not in (
        "y", "yes"
    ):
        return rules

    index = selections[choice]

    return [
        rule for position, rule in enumerate(rules)
        if position != index
    ]


def _output_path(source, filename):
    if (
        not filename
        or filename != filename.strip()
        or filename.startswith(".")
        or "/" in filename
        or chr(92) in filename
        or not filename.isprintable()
        or not filename.lower().endswith(".json")
    ):
        raise CredentialError("Select a valid new JSON filename.")

    return source.parent / filename


def save_new_configuration(destination, configuration, source_root=None):
    """Validate and publish a complete new file without overwriting."""

    payload = serialize_json(configuration) + "\n"

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=".ccv-credentials-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)

            if handle.write(payload) != len(payload):
                raise OSError("Incomplete configuration write.")

            handle.flush()
            os.fsync(handle.fileno())

        # Reuse the existing portable import validation.
        inspect_import(
            temporary,
            source_root=source_root,
        )

        # Atomically publish without replacing existing files.
        os.link(temporary, destination)

    except FileExistsError:
        raise CredentialError(
            "Output file already exists. Select a new filename."
        ) from None

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _preview_and_save(
    source, source_root, configuration, rules, reader, output
):
    if not rules:
        raise CredentialError("Configure at least one mapping.")

    result = transform_credentials(configuration, rules)

    section(output, "PROPOSED CREDENTIAL CHANGES")
    output(f"Total Devices: {result.total_devices}")
    output(f"Affected Devices: {result.changed_devices}")
    output(f"Protocol changes: {result.changed_protocols}")

    for change in result.changes:
        output(
            f"  {change.device_name!r} "
            f"({change.management_ip!r}) | "
            f"{change.protocol}: "
            f"{change.old_username!r} -> "
            f"{change.new_username!r}"
        )

    for protocol, username in result.unmatched_rules:
        output(
            f"Unmatched mapping: {protocol} / {username!r}"
        )

    if not result.changes:
        output("No credential changes. No file created.")
        return False

    default = source.stem + "-modified.json"

    filename = reader(
        f"New output filename [{default}]: "
    ).strip() or default

    destination = _output_path(source, filename)

    output(f"Original JSON: {str(source)!r}")
    output(f"Output JSON: {str(destination)!r}")
    output("The original configuration will be preserved.")

    if reader(
        "Apply changes and save? [y/N]: "
    ).strip().lower() not in ("y", "yes"):
        output("Save cancelled. No file created.")
        return False

    save_new_configuration(
        destination,
        result.configuration,
        source_root,
    )

    output(f"Modified JSON saved: {str(destination)!r}")
    output("No live Device changes performed.")

    return True


@dataclass
class CredentialPackageInput:
    path: Path
    package: dict = field(repr=False)


def read_package_input(path):
    """Recognize a migration package without displaying its data."""

    try:
        with Path(path).open("rb") as stream:
            content = stream.read(DEFAULT_MAX_BYTES + 1)

    except OSError:
        raise JsonFileError(
            "Cannot read selected credential input."
        ) from None

    if len(content) > DEFAULT_MAX_BYTES:
        raise CredentialError(
            "Credential input exceeds the supported size limit."
        )

    try:
        document = parse_json(content.decode("utf-8"))

    except (UnicodeError, ValueError):
        raise JsonFileError(
            "Invalid credential input JSON."
        ) from None

    if not isinstance(document, dict):
        return None

    is_package = (
        document.get("format") == PACKAGE_FORMAT
        or "components" in document
        and "manifest" in document
    )

    if not is_package:
        return None

    try:
        validate_package(document)

    except PackageError:
        raise CredentialError(
            "Invalid migration package or integrity mismatch."
        ) from None

    return CredentialPackageInput(
        Path(path), document
    )


def package_trees(package):
    """Validate and return only portable Device tree components."""

    validate_package(package)

    trees = {}

    for component in ("physical", "organization"):
        if component not in package["components"]:
            continue

        configuration = package["components"][component]["data"]

        # Reuse the same native hierarchy validation as assessment.
        _validate_import(configuration, None)

        trees[component] = configuration

    if not trees:
        raise CredentialError(
            "Package contains no Site/Device tree components."
        )

    return trees


def package_inventory(package):
    trees = package_trees(package)

    inventory = {
        protocol: {}
        for protocol in discover_usernames({
            "sites": [],
            "devices": [],
        })
    }

    for configuration in trees.values():
        discovered = discover_usernames(configuration)

        for protocol, usernames in discovered.items():
            for username, count in usernames.items():
                counts = inventory[protocol]

                counts[username] = (
                    counts.get(username, 0) + count
                )

    return {
        protocol: dict(sorted(usernames.items()))
        for protocol, usernames in inventory.items()
    }


def transform_package_credentials(package, rules):
    """Apply existing exact-match rules independently to each tree."""

    trees = package_trees(package)

    rules = tuple(rules)

    if not rules:
        raise CredentialError(
            "Configure at least one mapping."
        )

    components = {
        name: entry["data"]
        for name, entry in package["components"].items()
    }

    results = {}

    unmatched = {
        (rule.protocol, rule.old_username)
        for rule in rules
        if isinstance(rule, CredentialRule)
    }

    for component, configuration in trees.items():
        result = transform_credentials(
            configuration, rules
        )

        # Verify the complete modified tree.
        _validate_import(result.configuration, None)

        results[component] = result

        components[component] = result.configuration

        unmatched.intersection_update(
            result.unmatched_rules
        )

    if not any(result.changes for result in results.values()):
        return None, results, tuple(sorted(unmatched))

    source = package["manifest"]["source"]

    prepared = create_package(
        components,
        source_product=source["product"],
        source_version=source["version"],
        application_version=APPLICATION_VERSION,
    )

    validate_package(prepared)

    return prepared, results, tuple(sorted(unmatched))


def _preview_and_save_package(
    source, package, rules, reader, output
):
    prepared, results, unmatched = transform_package_credentials(
        package, rules
    )

    section(output, "PROPOSED PACKAGE CREDENTIAL CHANGES")

    output(
        "Device counts are tree entries, not necessarily "
        "unique physical appliances."
    )

    for component, result in results.items():
        output(
            f"{component}: "
            f"Devices={result.total_devices}, "
            f"Affected={result.changed_devices}, "
            f"Protocol changes={result.changed_protocols}"
        )

        for item in result.changes:
            output(
                f"  {item.device_name!r} "
                f"({item.management_ip!r}) | "
                f"{item.protocol}: "
                f"{item.old_username!r} -> "
                f"{item.new_username!r}"
            )

    for protocol, username in unmatched:
        output(
            f"Unmatched mapping: {protocol} / {username!r}"
        )

    if prepared is None:
        output("No credential changes. No file created.")
        return False

    default = source.stem + "-modified.json"

    filename = reader(
        f"New output filename [{default}]: "
    ).strip() or default

    destination = _output_path(source, filename)

    if os.path.lexists(destination):
        raise CredentialError(
            "Output file already exists. Select a new filename."
        )

    output(f"Original package: {str(source)!r}")
    output(f"Output package: {str(destination)!r}")

    output(
        f"Original package ID: "
        f"{package['manifest']['package_id']}"
    )

    output(
        f"Prepared package ID: "
        f"{prepared['manifest']['package_id']}"
    )

    output("Original SHA-256: " + package["sha256"])
    output("Prepared SHA-256: " + prepared["sha256"])

    output("Original package will be preserved.")
    output("LDAP and Scheduler configuration remain unchanged.")
    output("Protect the new package. Credentials are not encrypted.")

    if reader(
        "Apply changes and save? [y/N]: "
    ).strip().lower() not in ("y", "yes"):
        output("Save cancelled. No file created.")
        return False

    try:
        save_package(destination, prepared)

    except PackageError:
        raise CredentialError(
            "Cannot publish modified migration package. "
            "Check output filename and storage."
        ) from None

    output(
        f"Modified migration package saved: "
        f"{str(destination)!r}"
    )

    output("Package integrity: VERIFIED")
    output("No live Device changes performed.")

    return True


def modify_exported_credentials(
    reader, password_reader, output, read_input, back_exception
):
    selected = read_input()
    package = None

    if isinstance(selected, CredentialPackageInput):
        source = selected.path
        package = selected.package
        source_root = None
        configuration = None

        inventory = package_inventory(package)

        output(f"Selected migration package: {str(source)!r}")
        output("Package integrity: VERIFIED")

        for component, data in package_trees(package).items():
            output(
                f"{component}: Sites={len(data['sites'])}, "
                f"Devices={len(data['devices'])}"
            )

        output("Mappings apply to selected package Device entries.")

    else:
        source, source_root, summary = selected

        configuration = load_json(source)
        inventory = discover_usernames(configuration)

        output(f"Selected JSON: {str(source)!r}")
        output(f"Sites={summary.site_count}, Devices={summary.device_count}")

    rules = []
    output("Offline operation. Modifies an exported backup file; no live Device connection or API access.")

    _show_inventory(inventory, output)

    while True:
        output("\n" + MENU)
        output(f"Configured mappings: {len(rules)}")

        choice = reader("Select an option [1-7]: ").strip()

        if choice == "7":
            return

        try:
            if choice == "1":
                _show_inventory(inventory, output)

            elif choice == "2":
                additions = _interactive_rules(
                    inventory, reader, password_reader, output
                )

                rules = _add_rules(rules, additions)
                output("Credential mapping added.")

            elif choice in ("3", "4"):
                ini = _choose_ini(reader, output)

                kind = "cli" if choice == "3" else "snmpv3"

                additions = load_ini_rules(ini, kind)

                rules = _add_rules(rules, additions)
                output(f"Loaded {len(additions)} protocol mapping(s).")

            elif choice == "5":
                rules = _review_rules(rules, reader, output)

            elif choice == "6":
                if package is not None:
                    saved = _preview_and_save_package(
                        source, package, rules, reader, output
                    )
                else:
                    saved = _preview_and_save(
                        source, source_root, configuration,
                        rules, reader, output,
                    )

                if saved:
                    return

            else:
                output("Invalid credential menu selection.")

        except back_exception:
            output("Returned to credential menu.")

        except CredentialError as error:
            output(f"Invalid input: {error}")
