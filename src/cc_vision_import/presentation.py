"""ASCII-only formatting for interactive terminal output."""

from collections.abc import Callable, Iterable, Sequence


WIDTH = 60

OPERATIONS = {
    "1": ("EXPORT SITES AND DEVICES", "Read-only source discovery; writes a local backup file."),
    "2": ("IMPORT SITES AND DEVICES", "May create destination Sites and Devices after authorization."),
    "3": ("OFFLINE DEVICE CREDENTIAL PREPARATION", "Modifies an exported backup file; no live Device connection."),
    "4": ("EXPORT LDAP CONFIGURATION", "Read-only source discovery; exports LDAP permissions."),
    "5": ("IMPORT LDAP CONFIGURATION", "May create destination LDAP permissions after authorization."),
    "6": ("EXPORT SCHEDULER CONFIGURATION", "Read-only source discovery; exports selected Scheduler tasks."),
    "7": ("IMPORT SCHEDULER CONFIGURATION", "Assessment or authorized creation of destination Scheduler tasks."),
    "8": ("EXPORT COMPLETE MIGRATION PACKAGE", "Read-only source discovery; writes selected components to a package."),
    "9": ("MIGRATION COMPATIBILITY ASSESSMENT", "Validates a source backup against a live destination; no configuration writes."),
    "10": ("COMPLETE MIGRATION EXECUTION", "May create destination configuration; each phase requires authorization."),
    "11": ("BACKUP FILE MANAGEMENT", "Offline inspection only; no file deletion or live Device connection."),
    "12": ("APPLICATION INFORMATION", "Offline application and package information."),
}


def text(value: object) -> str:
    return "".join(
        character if 32 <= ord(character) < 127 else ascii(character)[1:-1]
        for character in str(value)
    )


def section(output: Callable[[str], None], title: str, description: str = "") -> None:
    output("\n " + text(title))
    output(" " + "-" * (WIDTH - 2))
    if description:
        output(text(description))


def table(
    output: Callable[[str], None],
    headings: Sequence[str],
    rows: Iterable[Sequence[object]],
) -> None:
    cells = [tuple(text(cell) for cell in row) for row in rows]
    if any(len(row) != len(headings) for row in cells):
        raise ValueError("Presentation table row does not match its headings.")
    widths = [
        max(len(text(heading)), *(len(row[index]) for row in cells))
        if cells else len(text(heading))
        for index, heading in enumerate(headings)
    ]
    header = tuple(text(heading) for heading in headings)
    separator = tuple("-" * width for width in widths)
    for row in (header, separator, *cells):
        output("  " + "  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())


def numbered_files(output: Callable[[str], None], names: Sequence[str]) -> None:
    width = max(2, len(str(len(names))))
    for index, name in enumerate(names, 1):
        output(f"  {index:0{width}d}. {text(repr(name))}")


def product_name(product: object) -> str:
    if product == "vision":
        return "APSolute Vision"
    if product == "cyber-controller":
        return "Cyber Controller"
    return repr(product)


def main_menu(version: str) -> str:
    lines = [
        "=" * WIDTH,
        "CCV CORE".center(WIDTH).rstrip(),
        "Controller Configuration Migration Utility".center(WIDTH).rstrip(),
        ("Version " + version).center(WIDTH).rstrip(),
        "APSolute Vision | Cyber Controller".center(WIDTH).rstrip(),
        "=" * WIDTH,
    ]
    groups = (
        ("SITE & DEVICE MANAGEMENT", (
            "Export Sites and Devices", "Import Sites and Devices", "Modify Device Credentials",
        )),
        ("LDAP PERMISSIONS", ("Export LDAP Configuration", "Import LDAP Configuration")),
        ("SCHEDULER MANAGEMENT", ("Export Scheduler Configuration", "Import Scheduler Configuration")),
        ("COMPLETE MIGRATION", (
            "Export Complete Configuration", "Assess Migration Compatibility", "Import Complete Configuration",
        )),
        ("APPLICATION UTILITIES", ("Manage Backup Files", "Application Information", "Exit Application")),
    )
    number = 1
    for title, options in groups:
        lines.extend(("", " " + title, " " + "-" * (WIDTH - 2)))
        for option in options:
            lines.append(f"  {number:02d}. {option}")
            number += 1
    lines.extend(("", "=" * WIDTH))
    return "\n".join(lines)
