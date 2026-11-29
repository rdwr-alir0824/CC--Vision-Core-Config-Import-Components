"""Interactive offline credential modification."""

import os
import tempfile
from pathlib import Path

from .credentials import (
    CredentialError,
    CredentialRule,
    discover_usernames,
    load_ini_rules,
    transform_credentials,
)
from .files import load_json, serialize_json
from .objects import inspect_import


MENU = """===== MODIFY EXPORTED CREDENTIALS =====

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
    output("\n===== EXISTING USERNAMES =====")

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

    output("\n===== AVAILABLE INI FILES =====")

    for index, path in enumerate(files, 1):
        output(f"{index}. {path.name!r}")

    if not files:
        output("No INI files in the current directory.")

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

    output("\n===== CONFIGURED MAPPINGS =====")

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

    output("\n===== PROPOSED CREDENTIAL CHANGES =====")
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


def modify_exported_credentials(
    reader, password_reader, output, read_input, back_exception
):
    source, source_root, summary = read_input()

    configuration = load_json(source)
    inventory = discover_usernames(configuration)

    rules = []

    output(f"Selected JSON: {str(source)!r}")
    output(f"Sites={summary.site_count}, Devices={summary.device_count}")
    output("Offline operation. No live API access required.")

    _show_inventory(inventory, output)

    while True:
        output("\n" + MENU)
        output(f"Configured mappings: {len(rules)}")

        choice = reader("Select option: ").strip()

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
                if _preview_and_save(
                    source, source_root, configuration,
                    rules, reader, output,
                ):
                    return

            else:
                output("Invalid credential menu selection.")

        except back_exception:
            output("Returned to credential menu.")

        except CredentialError as error:
            output(f"Invalid input: {error}")
