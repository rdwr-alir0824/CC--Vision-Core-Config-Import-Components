"""Thin interactive entry point for the independent legacy-first application."""

import argparse
import warnings
import os
from collections.abc import Callable, Sequence
from dataclasses import replace
from getpass import GetPassWarning, getpass
from pathlib import Path

from .tls_policy import TLSPolicyError, exceptions_allowed
from .config import ConfigError, ControllerConfig
from .client import ClientError
from .scheduler_schema import SchedulerError
from .scheduler_cli import export_menu, import_menu
from .migration_cli import run as run_migration, MigrationCliError
from .ldap_permissions import (
    LdapError,
    export_permissions,
    import_permissions,
    inspect_permissions,
)
from .contracts import JsonValue
from .credentials import CredentialError
from .credential_cli import (
    modify_exported_credentials,
    read_package_input,
)
from .files import JsonFileError
from .http_backend import ConnectionFactory
from .objects import (
    ExportError, ImportError, ImportSummary, export_objects, import_objects, inspect_import,
)


MENU = """CCV Core - Configuration Migration Utility

1. Export Sites and Devices
2. Import Sites and Devices
3. Modify exported credentials
4. Export LDAP configuration
5. Import LDAP configuration
6. Export Scheduler configuration
7. Import Scheduler configuration

8. Export complete migration package
9. Assess migration package compatibility
10. Import migration package

11. Manage backup files
12. Application information
13. Exit"""


class CliInputError(ValueError):
    pass


class OperationCancelled(Exception):
    pass


class BackToPrevious(Exception):
    pass


def _navigation_reader(
    reader: Callable[[str], str],
) -> Callable[[str], str]:

    def read(prompt: str) -> str:
        value = reader(prompt)
        command = value.strip().lower()

        if command == ":cancel":
            raise OperationCancelled

        if command == ":back":
            raise BackToPrevious

        return value

    return read


def _hidden_password(prompt: str) -> str:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            return getpass(prompt)
    except GetPassWarning:
        raise CliInputError("Hidden password input unavailable; use an interactive terminal.") from None


def _required(reader: Callable[[str], str], prompt: str) -> str:
    value = reader(prompt).strip()
    if not value:
        raise CliInputError("A required input was empty.")
    return value


def _confirm(reader: Callable[[str], str], prompt: str) -> bool:
    return reader(prompt).strip().lower() in ("y", "yes")


def _tree(reader: Callable[[str], str], *, both: bool = False) -> tuple[str, ...]:
    choices = {"1": ("Physical",), "2": ("Organization",)}
    if both:
        choices["3"] = ("Physical", "Organization")
    prompt = "Tree: 1 Physical, 2 Organization" + (", 3 Both" if both else "") + ": "
    choice = reader(prompt).strip()
    if choice not in choices:
        raise CliInputError("Invalid tree selection.")
    return choices[choice]



def _config(
    reader: Callable[[str], str], password_reader: Callable[[str], str],
    output: Callable[[str], None], *, source: bool,
) -> tuple[ControllerConfig, bool]:
    try:
        allow_exceptions = exceptions_allowed(
            os.environ.get(
                "CCV_ALLOW_INSECURE_TLS_EXCEPTION", "true"
            )
        )
    except TLSPolicyError as error:
        raise CliInputError(str(error)) from None

    product = "cyber-controller"
    product_selected = False
    address = ""
    username = ""
    first_step = 0 if source else 1
    step = first_step

    trusted_ca = os.environ.get("CCV_TRUSTED_CA") or None

    while True:
        try:
            if step == 0:
                default = (
                    "1" if product == "vision" else "2"
                )

                prompt = (
                    "Source product: 1 Vision, "
                    "2 Cyber Controller"
                )

                if product_selected:
                    prompt += f" [{default}]"

                choice = reader(prompt + ": ").strip()

                if not choice and product_selected:
                    choice = default

                if choice not in ("1", "2"):
                    raise CliInputError(
                        "Invalid source product selection."
                    )

                product = (
                    "vision"
                    if choice == "1"
                    else "cyber-controller"
                )

                product_selected = True
                step = 1

            elif step == 1:
                prompt = "Controller address"

                if address:
                    prompt += f" [{address!r}]"

                value = reader(prompt + ": ").strip()
                address = value or address
                step = 2

            elif step == 2:
                prompt = "Username"

                if username:
                    prompt += f" [{username!r}]"

                value = reader(prompt + ": ")
                username = value or username
                step = 3

            elif step == 3:
                config = ControllerConfig(
                    address=address,
                    username=username,
                    password=password_reader("Password: "),
                    product=product,
                    trusted_ca=trusted_ca,
                )

                step = 4

            elif step == 4:
                return _select_tls(
                    config,
                    reader,
                    output,
                    allow_exceptions=allow_exceptions,
                )

        except BackToPrevious:
            if step == first_step:
                raise

            if step == 4:
                # Return to the visible username prompt.
                # Passwords must be entered again.
                del config
                step = 2
            else:
                step -= 1

            output("Returned to previous input.")


def _select_tls(
    config: ControllerConfig,
    reader: Callable[[str], str],
    output: Callable[[str], None],
    *,
    allow_exceptions: bool,
) -> tuple[ControllerConfig, bool]:
    verify = reader(
        "Verify TLS certificates? [Y/n]: "
    ).strip().lower()

    if verify in ("", "y", "yes"):
        return replace(config, verify_tls=True), False

    if verify not in ("n", "no"):
        raise CliInputError("Invalid TLS verification selection.")

    if not allow_exceptions:
        raise CliInputError(
            "This deployment prohibits insecure TLS exceptions."
        )

    output(
        "WARNING: Controller identity is NOT VERIFIED "
        "with unverified TLS."
    )

    if not _confirm(
        reader,
        "Authorize unverified TLS for this operation/session only? [y/N]: ",
    ):
        raise OperationCancelled

    return replace(config, verify_tls=False), True


def _path(value: str) -> Path:
    try:
        path = Path(value).expanduser().resolve()
        if path.is_dir():
            raise CliInputError("Select a JSON filename, not a directory.")
        return path
    except (ValueError, OSError):
        raise CliInputError("Cannot access the selected file path.") from None


def _edit_connection(
    field: str,
    config: ControllerConfig,
    tls_authorized: bool,
    reader: Callable[[str], str],
    password_reader: Callable[[str], str],
    output: Callable[[str], None],
) -> tuple[ControllerConfig, bool]:

    if field == "2":
        address = _required(reader, "Controller address: ")

        new_config = replace(
            config,
            address=address,
            verify_tls=True,
        )

        if not config.verify_tls:
            output(
                "Previous unverified TLS authorization cleared. "
                "Edit TLS verification to authorize the new destination."
            )

        return new_config, False

    if field == "3":
        return replace(
            config,
            username=_required(reader, "Username: "),
        ), tls_authorized

    if field == "4":
        return replace(
            config,
            password=password_reader("Password: "),
        ), tls_authorized

    if field == "5":
        allow_exceptions = exceptions_allowed(
            os.environ.get(
                "CCV_ALLOW_INSECURE_TLS_EXCEPTION", "true"
            )
        )

        return _select_tls(
            config,
            reader,
            output,
            allow_exceptions=allow_exceptions,
        )

    raise CliInputError("Invalid connection parameter.")


def _export_paths(
    reader: Callable[[str], str],
    trees: tuple[str, ...],
    previous: dict[str, Path] | None = None,
) -> dict[str, Path]:

    paths: dict[str, Path] = {}
    previous = previous or {}

    for tree in trees:
        default = str(
            previous.get(tree, Path(tree.lower() + ".json"))
        )

        choice = reader(
            f"{tree} output filename [{default}]: "
        ).strip()

        if choice.lower() == "q":
            raise OperationCancelled

        paths[tree] = _path(choice or default)

    if len(set(paths.values())) != len(paths):
        raise CliInputError(
            "Each selected tree requires a different output file."
        )

    return paths


def _export(
    reader: Callable[[str], str], password_reader: Callable[[str], str],
    output: Callable[[str], None], factory: ConnectionFactory | None, allow_live: bool,
) -> None:
    config, tls_authorized = _config(
        reader, password_reader, output, source=True
    )

    trees = _tree(reader, both=True)

    output(
        "WARNING: Exported JSON may contain "
        "sensitive Device credentials. Protect these files."
    )

    paths = _export_paths(reader, trees)

    while True:
        output("\n===== REVIEW EXPORT PARAMETERS =====")

        product_name = (
            "APSolute Vision"
            if config.product == "vision"
            else "Cyber Controller"
        )

        output(f"Source product: {product_name}")
        output(f"Controller: {config.origin}")
        output(f"Username: {config.username!r}")
        output("Password: [configured]")

        output(
            "TLS verification: "
            + ("Enabled" if config.verify_tls else "Disabled")
        )

        output("Selected trees: " + ", ".join(trees))
        output("\nOutput files:")

        for tree in trees:
            output(f"  {tree}: {paths[tree]}")

        output("\nY. Proceed with export")
        output("E. Edit parameters")
        output("N. Cancel operation")

        choice = reader(
            "Proceed with export? [y/N/e]: "
        ).strip().lower()

        if choice in ("y", "yes"):
            break

        if choice != "e":
            raise OperationCancelled

        output("\n===== EDIT EXPORT PARAMETERS =====")
        output("1. Source product")
        output("2. Controller address")
        output("3. Username")
        output("4. Password")
        output("5. TLS verification")
        output("6. Selected trees")
        output("7. Output filenames")
        output("B. Back to review")
        output("Q. Cancel operation")

        try:
            field = reader("Select parameter: ").strip().lower()
        except BackToPrevious:
            continue

        if field == "b":
            continue

        if field == "q":
            raise OperationCancelled

        try:
            if field == "1":
                product = reader(
                    "Source product: 1 Vision, 2 Cyber Controller: "
                ).strip()

                if product not in ("1", "2"):
                    raise CliInputError(
                        "Invalid source product selection."
                    )

                new_product = (
                    "vision"
                    if product == "1"
                    else "cyber-controller"
                )

                if new_product != config.product:
                    if not config.verify_tls:
                        output(
                            "Previous unverified TLS "
                            "authorization cleared."
                        )

                    config = replace(
                        config,
                        product=new_product,
                        verify_tls=True,
                    )

                    tls_authorized = False

            elif field in ("2", "3", "4", "5"):
                config, tls_authorized = _edit_connection(
                    field,
                    config,
                    tls_authorized,
                    reader,
                    password_reader,
                    output,
                )

            elif field == "6":
                new_trees = _tree(reader, both=True)

                new_paths = _export_paths(
                    reader,
                    new_trees,
                    previous=paths,
                )

                trees = new_trees
                paths = new_paths

            elif field == "7":
                paths = _export_paths(
                    reader,
                    trees,
                    previous=paths,
                )

            else:
                output("Invalid parameter selection.")

        except BackToPrevious:
            output("Returned to parameter review.")

        except CliInputError as error:
            output(f"Invalid input: {error}")
            output("Previous parameters retained.")

        except (ConfigError, TLSPolicyError):
            output("Invalid controller or TLS settings.")
            output("Previous parameters retained.")

        except OSError:
            output("Cannot access selected file.")
            output("Previous parameters retained.")

    # Confirm all replacements before any export starts.
    for path in paths.values():
        if path.exists() and not _confirm(
            reader,
            f"Replace existing export {path}? [y/N]: ",
        ):
            raise OperationCancelled

    try:
        results = export_objects(
            config, paths, tls_exception_authorized=tls_authorized,
            connection_factory=factory, allow_live=allow_live,
        )
    except (KeyboardInterrupt, EOFError):
        output("Export interrupted; no complete result is confirmed. Check the selected output files.")
        raise
    for tree, result in results.items():
        output(
            f"{tree}: {result.status}; output={paths[tree]}; "
            f"Sites={result.site_count}, Devices={result.device_count}"
        )
        if result.status == "FAILED":
            output(f"  Incomplete export: {result.error_code} at {result.failed_step}.")
        if result.cleanup_failed:
            output("  Local API session cleanup failed.")


def _summary(
    output: Callable[[str], None], config: ControllerConfig, tree: str,
    path: Path, summary: ImportSummary,
) -> None:
    output(f"Destination controller: {config.origin}")
    output(f"Destination tree: {tree}")
    output(f"Input JSON: {path}")
    output(f"Source root: {summary.source_root_name!r}; ID={summary.source_root_id!r}")
    output(f"Sites={summary.site_count}, Devices={summary.device_count}")
    if summary.destination_root_id is not None:
        output(
            f"Destination root: {summary.destination_root_name!r}; "
            f"ID={summary.destination_root_id!r}"
        )
    output("WARNING: Import creates objects on the selected destination.")
    output("Conflicting objects will not be automatically updated, moved or deleted.")
    output("Automatic rollback is not supported.")


def _choose_import_file(
    reader: Callable[[str], str],
    output: Callable[[str], None],
) -> Path:
    directory = Path.cwd()

    files = sorted(
        (
            path for path in directory.iterdir()
            if path.suffix.lower() == ".json"
            and not path.is_symlink()
            and path.is_file()
        ),
        key=lambda path: (path.name.casefold(), path.name),
    )

    output("\nAvailable JSON files:")

    if files:
        for index, path in enumerate(files, 1):
            output(f"{index}. {path.name!r}")
    else:
        output("No JSON files found in the current directory.")

    output("Q. Cancel operation")

    choice = _required(
        reader,
        "Select file number or enter filename: ",
    )

    if choice.lower() == "q":
        raise OperationCancelled

    if choice.isdecimal():
        selections = {
            str(index): path
            for index, path in enumerate(files, 1)
        }

        if choice not in selections:
            raise CliInputError("Invalid JSON file selection.")

        return _path(str(selections[choice]))

    return _path(choice)


def _read_import(
    reader: Callable[[str], str],
    output: Callable[[str], None],
    *,
    path: Path | None = None,
) -> tuple[Path, dict[str, JsonValue] | None, ImportSummary]:
    if path is None:
        path = _choose_import_file(reader, output)
    source_root: dict[str, JsonValue] | None = None

    try:
        summary = inspect_import(path)
    except ImportError as error:
        if error.code != "source_root_required":
            raise

        output("This older file requires explicit source-root identification.")

        source_root = {
            "id": _required(reader, "Source root ID: "),
            "name": _required(reader, "Source root name: "),
        }

        summary = inspect_import(path, source_root=source_root)

    return path, source_root, summary


def _read_credential_input(reader, output):
    path = _choose_import_file(reader, output)

    package = read_package_input(path)

    if package is not None:
        return package

    return _read_import(
        reader, output, path=path
    )


def _import(
    reader: Callable[[str], str], password_reader: Callable[[str], str],
    output: Callable[[str], None], factory: ConnectionFactory | None, allow_live: bool,
) -> None:
    while True:
        path, source_root, summary = _read_import(
            reader, output
        )

        try:
            config, tls_authorized = _config(
                reader, password_reader, output, source=False
            )
            break

        except BackToPrevious:
            output("Returned to input file selection.")

    tree = _tree(reader)[0]

    while True:
        output("\n===== REVIEW IMPORT PARAMETERS =====")
        _summary(output, config, tree, path, summary)

        output(f"Username: {config.username!r}")
        output("Password: [configured]")
        output(
            "TLS verification: "
            + ("Enabled" if config.verify_tls else "Disabled")
        )

        output("\nY. Proceed to destination discovery")
        output("E. Edit parameters")
        output("N. Cancel operation")

        choice = reader(
            "Proceed to destination login/discovery? [y/N/e]: "
        ).strip().lower()

        if choice in ("y", "yes"):
            break

        if choice != "e":
            raise OperationCancelled

        output("\n===== EDIT IMPORT PARAMETERS =====")
        output("1. Input JSON file")
        output("2. Controller address")
        output("3. Username")
        output("4. Password")
        output("5. TLS verification")
        output("6. Destination tree")
        output("B. Back to review")
        output("Q. Cancel operation")

        try:
            field = reader("Select parameter: ").strip().lower()
        except BackToPrevious:
            continue

        if field == "b":
            continue

        if field == "q":
            raise OperationCancelled

        try:
            if field == "1":
                path, source_root, summary = _read_import(
                    reader, output
                )

            elif field in ("2", "3", "4", "5"):
                config, tls_authorized = _edit_connection(
                    field,
                    config,
                    tls_authorized,
                    reader,
                    password_reader,
                    output,
                )

            elif field == "6":
                tree = _tree(reader)[0]

            else:
                output("Invalid parameter selection.")

        except BackToPrevious:
            output("Returned to parameter review.")

        except CliInputError as error:
            output(f"Invalid input: {error}")
            output("Previous parameter retained.")

        except (ConfigError, TLSPolicyError):
            output("Invalid controller or TLS settings.")
            output("Previous parameter retained.")

        except ImportError as error:
            output(
                f"Invalid input file: {error.code} at {error.step}."
            )
            output("Previous input file retained.")

        except OSError:
            output("Cannot access selected file.")
            output("Previous parameter retained.")

    def confirm_destination(actual: ImportSummary) -> bool:
        _summary(output, config, tree, path, actual)
        try:
            return _confirm(
                reader,
                "Create objects under this destination root? [y/N]: ",
            )
        except (BackToPrevious, OperationCancelled):
            return False

    try:
        result = import_objects(
            config, path, tree, source_root=source_root,
            tls_exception_authorized=tls_authorized,
            connection_factory=factory, allow_live=allow_live,
            confirm_destination=confirm_destination,
        )
    except (KeyboardInterrupt, EOFError):
        output("Import interrupted. Any attempted writes need destination review; no automatic rollback.")
        raise
    if result.error_code == "import_cancelled":
        output("Import cancelled before object writes.")
    else:
        output(f"Import: {result.status}")
    for kind, counts in result.counts.items():
        output(
            f"{kind}s: SUCCESS={counts['SUCCESS']}, SKIPPED={counts['SKIPPED']}, "
            f"FAILED={counts['FAILED']}"
        )
    for item in result.objects:
        if item.status == "FAILED":
            output(f"  {item.object_type} ID={item.source_id!r}: FAILED; {item.reason}")
    if result.error_code and result.error_code != "import_cancelled":
        output(f"  Operation failure: {result.error_code} at {result.failed_step}.")
    if result.cleanup_failed:
        output("  Local API session cleanup failed.")



def _ldap_connection_review(output, config):
    product = (
        "APSolute Vision"
        if config.product == "vision"
        else "Cyber Controller"
    )

    output(f"Controller product: {product}")
    output(f"Controller: {config.origin}")
    output(f"Username: {config.username!r}")
    output("Password: [configured]")
    output(
        "TLS verification: "
        + ("Enabled" if config.verify_tls else "Disabled")
    )


def _export_scheduler(
    reader, password_reader, output, factory, allow_live,
):
    return export_menu(
        reader, password_reader, output, factory, allow_live,
        config_fn=_config,
        path_fn=_path,
        confirm_fn=_confirm,
        review_fn=_ldap_connection_review,
    )


def _import_scheduler(
    reader, password_reader, output, factory, allow_live,
):
    return import_menu(
        reader, password_reader, output, factory, allow_live,
        config_fn=_config,
        choose_file=_choose_import_file,
        confirm_fn=_confirm,
        review_fn=_ldap_connection_review,
    )


def _export_ldap(
    reader, password_reader, output, factory, allow_live,
):
    config, tls_authorized = _config(
        reader, password_reader, output, source=True
    )

    filename = reader(
        "LDAP output filename [ldap_object_permissions.json]: "
    ).strip()

    if filename.lower() == "q":
        raise OperationCancelled

    path = _path(
        filename or "ldap_object_permissions.json"
    )

    if path.suffix.lower() != ".json":
        raise CliInputError("A JSON filename is required.")

    output("\n===== REVIEW LDAP EXPORT =====")

    _ldap_connection_review(output, config)

    output(f"Output JSON: {path}")
    output("Scope: LDAP object permissions and role associations.")
    output("Protect exported permission configuration files.")

    if not _confirm(reader, "Proceed with LDAP export? [y/N]: "):
        raise OperationCancelled

    if path.exists() and not _confirm(
        reader, f"Replace existing export {path}? [y/N]: "
    ):
        raise OperationCancelled

    count = export_permissions(
        config,
        path,
        tls_exception_authorized=tls_authorized,
        connection_factory=factory,
        allow_live=allow_live,
    )

    output(f"LDAP export: SUCCESS; Objects={count}")
    output(f"Output JSON: {path}")


def _import_ldap(
    reader, password_reader, output, factory, allow_live,
):
    path = _choose_import_file(reader, output)
    count = inspect_permissions(path)

    output(f"Selected LDAP JSON: {path}")
    output(f"LDAP objects: {count}")

    if not count:
        output("No LDAP objects to import.")
        return

    product = reader(
        "Destination product: 1 Vision, 2 Cyber Controller: "
    ).strip()

    if product not in ("1", "2"):
        raise CliInputError("Invalid destination product.")

    config, tls_authorized = _config(
        reader, password_reader, output, source=False
    )

    config = replace(
        config,
        product=(
            "vision"
            if product == "1"
            else "cyber-controller"
        ),
    )

    output("\n===== REVIEW LDAP IMPORT =====")

    _ldap_connection_review(output, config)

    output(f"Input JSON: {path}")
    output(f"LDAP objects: {count}")
    output("Existing permissions will not be overwritten.")
    output("Role scopes will not be automatically broadened.")
    output("Destination roles and network policies must be compatible.")
    output("Automatic rollback is not supported.")

    if not _confirm(
        reader,
        "Proceed to destination discovery? [y/N]: ",
    ):
        raise OperationCancelled

    def confirm(plan):
        output("\n===== LDAP IMPORT PLAN =====")

        for row in plan:
            output(
                f"[{row.status}] {row.group!r}: {row.reason}"
            )

        creates = sum(
            row.status == "CREATE" for row in plan
        )

        output(f"LDAP objects to create: {creates}")

        if not creates:
            output("No new LDAP permissions to create.")
            return False

        return _confirm(
            reader,
            "Authorize LDAP permission creation? [y/N]: ",
        )

    try:
        results = import_permissions(
            config,
            path,
            confirm=confirm,
            tls_exception_authorized=tls_authorized,
            connection_factory=factory,
            allow_live=allow_live,
        )
    except (KeyboardInterrupt, EOFError):
        output(
            "LDAP import interrupted. "
            "Check destination state before retrying."
        )
        raise

    output("\n===== LDAP IMPORT RESULTS =====")

    for row in results:
        output(
            f"[{row.status}] {row.group!r}: {row.reason}"
        )

    for status in (
        "SUCCESS",
        "SKIPPED",
        "CONFLICT",
        "FAILED",
        "CANCELLED",
        "NOT_ATTEMPTED",
    ):
        total = sum(row.status == status for row in results)
        output(f"{status}: {total}")


def _integrated_operation(mode):
    def operation(
        reader, password_reader, output, factory, allow_live
    ):
        return run_migration(
            mode,
            reader, password_reader, output, factory, allow_live,
            config_fn=_config,
            path_fn=_path,
            choose_file=_choose_import_file,
            confirm_fn=_confirm,
            review_fn=_ldap_connection_review,
            navigation_exceptions=(
                BackToPrevious,
                OperationCancelled,
            ),
        )

    return operation


def _prepare_uploaded_file(
    filename: str,
    directory: Path,
    stream,
) -> Path:
    """Copy an uploaded file without replacing existing data."""
    import shutil
    import tempfile

    if (
        not filename
        or filename != filename.strip()
        or filename.startswith(".")
        or "/" in filename
        or chr(92) in filename
        or not filename.isprintable()
        or not filename.lower().endswith((".json", ".ini"))
    ):
        raise CliInputError("Invalid JSON or INI filename.")

    destination = directory / filename

    fd, temporary_name = tempfile.mkstemp(
        prefix=".ccv-incoming-",
        dir=directory,
    )

    temporary = Path(temporary_name)

    try:
        with os.fdopen(fd, "wb") as handle:
            shutil.copyfileobj(stream, handle)
            handle.flush()
            os.fsync(handle.fileno())

        # Publish the complete file without overwriting an
        # existing file, directory or symbolic link.
        os.link(temporary, destination)

    except FileExistsError:
        raise CliInputError(
            "Destination file already exists. "
            "Use a different filename."
        ) from None

    finally:
        temporary.unlink(missing_ok=True)

    return destination


def main(
    argv: Sequence[str] | None = None, *,
    input_fn: Callable[[str], str] | None = None,
    password_fn: Callable[[str], str] | None = None,
    output_fn: Callable[[str], None] | None = None,
    connection_factory: ConnectionFactory | None = None,
) -> int:
    parser = argparse.ArgumentParser(description="CCV Core - Interactive configuration export/import.")
    modes = parser.add_mutually_exclusive_group()

    modes.add_argument(
        "--allow-live", action="store_true",
        help="Enable live dispatch with operation confirmation.",
    )

    modes.add_argument(
        "--interactive-live", action="store_true",
        help="Request explicit live authorization for each operation.",
    )
    modes.add_argument(
        "--prepare-file",
        metavar="FILENAME",
        help="Prepare an uploaded JSON or INI file from standard input.",
    )

    args = parser.parse_args(argv)
    reader = input if input_fn is None else input_fn
    password_reader = _hidden_password if password_fn is None else password_fn
    output = print if output_fn is None else output_fn

    if args.prepare_file is not None:
        import sys

        try:
            destination = _prepare_uploaded_file(
                args.prepare_file,
                Path.cwd(),
                sys.stdin.buffer,
            )
        except CliInputError as error:
            output(f"File preparation failed: {error}")
            return 1
        except OSError:
            output(
                "File preparation failed. "
                "Check runtime storage and destination."
            )
            return 1

        output(f"Prepared file: {destination.name!r}")
        return 0
    if args.interactive_live:
        output(
            "Interactive mode. Live operations require "
            "explicit authorization."
        )
    elif not args.allow_live and connection_factory is None:
        output(
            "Live API dispatch disabled. "
            "--allow-live requires separate authorization."
        )
    while True:
        try:
            output(MENU)
            choice = reader("Select option: ").strip()
            if choice == "13":
                output("Goodbye.")
                return 0
            if choice == "3":
                try:
                    output(
                        "Navigation: :back, :cancel "
                        "(visible input prompts only)."
                    )

                    navigation = _navigation_reader(reader)

                    modify_exported_credentials(
                        navigation,
                        password_reader,
                        output,
                        lambda: _read_credential_input(navigation, output),
                        BackToPrevious,
                    )

                except (BackToPrevious, OperationCancelled):
                    output("Credential operation cancelled.")

                except (
                    CliInputError,
                    CredentialError,
                    JsonFileError,
                ) as error:
                    output(f"Invalid input: {error}")

                except ImportError as error:
                    output(
                        f"Invalid configuration: "
                        f"{error.code} at {error.step}."
                    )

                except OSError:
                    output("Cannot access selected credential files.")

            elif choice in ("1", "2", "4", "5", "6", "7", "8", "9", "10", "11", "12"):
                try:
                    live_authorized = args.allow_live

                    if args.interactive_live and choice not in ("11", "12"):
                        output(
                            "This operation requires live "
                            "controller access."
                        )

                        if not _confirm(
                            reader,
                            "Authorize live API access for this operation? [y/N]: ",
                        ):
                            raise OperationCancelled

                        live_authorized = True

                    operations = {
                        "1": _export,
                        "2": _import,
                        "4": _export_ldap,
                        "5": _import_ldap,
                        "6": _export_scheduler,
                        "7": _import_scheduler,
                        "8": _integrated_operation("export"),
                        "9": _integrated_operation("assess"),
                        "10": _integrated_operation("execute"),
                        "11": _integrated_operation("inspect"),
                        "12": _integrated_operation("info"),
                    }

                    if (
                        choice in ("4", "5", "6", "7", "8", "9", "10")
                        and not live_authorized
                        and connection_factory is None
                    ):
                        output("Live API dispatch disabled.")
                        continue

                    operation = operations[choice]

                    output(
                        "Navigation: :back, :cancel "
                        "(visible input prompts only)."
                    )

                    operation(
                        _navigation_reader(reader),
                        password_reader,
                        output,
                        connection_factory,
                        live_authorized,
                    )
                except BackToPrevious:
                    output(
                        "Returned to main menu "
                        "before new writes were requested."
                    )
                except OperationCancelled:
                    output("Operation cancelled before new writes were requested.")
                except (CliInputError, MigrationCliError) as error:
                    output(f"Invalid input: {error}")
                except ConfigError:
                    output("Invalid controller settings or credentials.")
                except (LdapError, SchedulerError, JsonFileError) as error:
                    output(f"{'Scheduler' if choice in ('6', '7') else 'LDAP'} validation failed: {error}")
                except ClientError:
                    output(
                        ("Scheduler" if choice in ("6", "7") else "LDAP") + " API operation failed. "
                        "Check controller access and configuration."
                    )
                except (ExportError, ImportError) as error:
                    output(f"Operation failed: {error.code} at {error.step}.")
                except OSError:
                    output("Cannot access the selected input/output file.")
            else:
                output("Invalid menu choice; enter a number from 1 to 13.")
        except (KeyboardInterrupt, EOFError) as error:
            output("\nCancelled; exiting.")
            if "Local API session cleanup failed." in getattr(error, "__notes__", ()):
                output("Local API session cleanup failed.")
            return 0


def _configure_terminal() -> None:
    """Match the container erase key to the launching terminal."""
    import atexit
    import os
    import sys

    erase = os.environ.get("CCV_TERMINAL_ERASE", "")

    if erase not in ("8", "127") or not sys.stdin.isatty():
        return

    try:
        import termios
    except ImportError:
        return

    fd = sys.stdin.fileno()

    try:
        original = termios.tcgetattr(fd)
        settings = list(original)
        settings[6] = list(original[6])
        settings[6][termios.VERASE] = bytes([int(erase)])

        termios.tcsetattr(fd, termios.TCSANOW, settings)
    except (OSError, termios.error):
        raise SystemExit("CCV Core: Cannot configure interactive terminal.")

    def restore_terminal():
        try:
            termios.tcsetattr(fd, termios.TCSANOW, original)
        except (OSError, termios.error):
            pass

    atexit.register(restore_terminal)


def _configure_line_editing() -> None:
    """Enable visible-input editing without storing history."""
    import sys

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return

    from builtins import ImportError as PythonImportError

    try:
        import readline
    except PythonImportError:
        print(
            "Advanced cursor editing is unavailable "
            "in this Python runtime."
        )
        return

    readline.set_auto_history(False)

    backend = getattr(readline, "backend", None)

    if backend == "editline":
        # Keep the platform's existing key bindings.
        return

    readline.parse_and_bind("set editing-mode emacs")

    for binding in (
        r'"\C-h": backward-delete-char',
        r'"\C-?": backward-delete-char',
        r'"\e[D": backward-char',
        r'"\e[C": forward-char',
        r'"\eOD": backward-char',
        r'"\eOC": forward-char',
        r'"\e[H": beginning-of-line',
        r'"\e[F": end-of-line',
        r'"\eOH": beginning-of-line',
        r'"\eOF": end-of-line',
        r'"\e[1~": beginning-of-line',
        r'"\e[4~": end-of-line',
        r'"\e[3~": delete-char',
    ):
        readline.parse_and_bind(binding)


if __name__ == "__main__":
    _configure_terminal()
    _configure_line_editing()
    raise SystemExit(main())
