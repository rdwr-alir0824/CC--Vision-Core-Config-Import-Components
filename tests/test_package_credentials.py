import tempfile
import unittest

from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

from cc_vision_import.ccv import main
from cc_vision_import.credentials import (
    CredentialError,
    CredentialRule,
)

from cc_vision_import import credential_cli as cli

from cc_vision_import.migration_package import (
    create_package,
    load_package,
    save_package,
    validate_package,
)


OLD_SECRET = "synthetic-original-secret"
NEW_SECRET = "synthetic-replacement-secret"


def tree(label, address):
    root = label + "-root"

    return {
        "source_root": {
            "id": root,
            "name": label,
        },
        "sites": [],
        "devices": [{
            "id": label + "-device",
            "name": label + " Device",
            "type": "DefensePro",
            "managementIp": address,
            "parentOrmID": root,
            "deviceAccess": {
                "cliUsername": "old-user",
                "cliPassword": OLD_SECRET,
                "httpUsername": "old-user",
                "httpPassword": OLD_SECRET,
                "httpsUsername": "old-user",
                "httpsPassword": OLD_SECRET,
                "snmpV3Username": "old-snmp",
                "snmpV3AuthenticationPassword": OLD_SECRET,
                "snmpV3PrivacyPassword": OLD_SECRET,
            },
        }],
    }


class PackageCredentialTests(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)
        self.input_path = self.root / "package.json"
        self.output_path = self.root / "modified.json"

        self.components = {
            "physical": tree("Physical", "192.0.2.10"),
            "organization": tree("Organization", "192.0.2.20"),
            "ldap": [],
            "scheduler": {
                "format": "ccv-core-scheduler",
                "schema_version": "1.0",
                "references": {"devices": []},
                "tasks": [],
            },
        }

        self.package = create_package(
            self.components,
            source_product="vision",
            source_version="5.4.9",
            application_version="0.8.4",
        )

        save_package(self.input_path, self.package)

        self.rule = CredentialRule(
            "CLI", "old-user", "new-user",
            (NEW_SECRET,),
        )

    def run_cli(self, inputs):
        messages = []

        password = Mock(return_value=NEW_SECRET)

        result = main(
            ["--interactive-live"],
            input_fn=Mock(
                side_effect=[*inputs, "13"]
            ),
            password_fn=password,
            output_fn=messages.append,
        )

        self.assertEqual(result, 0)

        output = "\n".join(messages)

        self.assertNotIn(OLD_SECRET, output)
        self.assertNotIn(NEW_SECRET, output)

        return output

    def test_combined_username_inventory(self):
        inventory = cli.package_inventory(self.package)

        self.assertEqual(
            inventory["CLI"]["old-user"], 2
        )

        self.assertEqual(
            inventory["SNMPv3"]["old-snmp"], 2
        )

    def test_transform_preserves_original_and_other_components(self):
        original = deepcopy(self.package)

        prepared, results, unmatched = (
            cli.transform_package_credentials(
                self.package, [self.rule]
            )
        )

        validate_package(prepared)

        self.assertEqual(self.package, original)
        self.assertEqual(unmatched, ())

        self.assertEqual(
            prepared["manifest"]["source"],
            original["manifest"]["source"],
        )

        self.assertNotEqual(
            prepared["manifest"]["package_id"],
            original["manifest"]["package_id"],
        )

        self.assertNotEqual(
            prepared["sha256"], original["sha256"]
        )

        self.assertEqual(
            prepared["application_version"], "1.0.0"
        )

        for component in ("physical", "organization"):
            access = prepared["components"][component][
                "data"
            ]["devices"][0]["deviceAccess"]

            self.assertEqual(access["cliUsername"], "new-user")
            self.assertEqual(access["cliPassword"], NEW_SECRET)

            self.assertEqual(access["httpPassword"], OLD_SECRET)

            self.assertEqual(
                results[component].changed_protocols, 1
            )

        for component in ("ldap", "scheduler"):
            self.assertEqual(
                prepared["components"][component],
                original["components"][component],
            )

    def test_unmatched_rules_aggregated_across_trees(self):
        components = deepcopy(self.components)

        components["physical"]["devices"][0][
            "deviceAccess"
        ]["cliUsername"] = "different-user"

        package = create_package(
            components,
            source_product="vision",
            application_version="0.8.4",
        )

        prepared, results, unmatched = (
            cli.transform_package_credentials(
                package, [self.rule]
            )
        )

        self.assertIsNotNone(prepared)
        self.assertEqual(unmatched, ())
        self.assertEqual(
            results["physical"].changed_protocols, 0
        )
        self.assertEqual(
            results["organization"].changed_protocols, 1
        )

    def test_snmpv3_transformation(self):
        rule = CredentialRule(
            "SNMPv3",
            "old-snmp",
            "new-snmp",
            ("synthetic-auth", "synthetic-privacy"),
        )

        prepared, _, _ = cli.transform_package_credentials(
            self.package, [rule]
        )

        for component in ("physical", "organization"):
            access = prepared["components"][component][
                "data"
            ]["devices"][0]["deviceAccess"]

            self.assertEqual(
                access["snmpV3Username"], "new-snmp"
            )

            self.assertEqual(
                access["snmpV3AuthenticationPassword"],
                "synthetic-auth",
            )

            self.assertEqual(
                access["snmpV3PrivacyPassword"],
                "synthetic-privacy",
            )

    def test_no_change_does_not_create_package(self):
        rule = CredentialRule(
            "CLI",
            "missing-user",
            "new-user",
            (NEW_SECRET,),
        )

        prepared, _, unmatched = (
            cli.transform_package_credentials(
                self.package, [rule]
            )
        )

        self.assertIsNone(prepared)
        self.assertEqual(
            unmatched, (("CLI", "missing-user"),)
        )

    def test_duplicate_rules_rejected(self):
        with self.assertRaises(CredentialError):
            cli.transform_package_credentials(
                self.package, [self.rule, self.rule]
            )

    def test_package_without_device_trees(self):
        package = create_package(
            {"ldap": []},
            source_product="vision",
            application_version="0.8.4",
        )

        with self.assertRaises(CredentialError):
            cli.package_inventory(package)

    def test_tampered_package_rejected(self):
        data = deepcopy(self.package)

        data["components"]["physical"]["data"][
            "devices"
        ][0]["deviceAccess"]["cliPassword"] = "tampered"

        from cc_vision_import.files import save_json

        save_json(self.input_path, data)

        with self.assertRaises(CredentialError):
            cli.read_package_input(self.input_path)

    def test_cli_package_save(self):
        original = self.input_path.read_bytes()

        output = self.run_cli([
            "3", str(self.input_path),
            "2", "1", "1", "new-user",
            "6", self.output_path.name, "y",
        ])

        self.assertIn(
            "Modified migration package saved:", output
        )

        self.assertEqual(
            self.input_path.read_bytes(), original
        )

        prepared = load_package(self.output_path)

        for component in ("physical", "organization"):
            access = prepared["components"][component][
                "data"
            ]["devices"][0]["deviceAccess"]

            self.assertEqual(
                access["cliPassword"], NEW_SECRET
            )

    def test_cli_cancel_preserves_original(self):
        original = self.input_path.read_bytes()

        output = self.run_cli([
            "3", str(self.input_path),
            "2", "1", "1", "new-user",
            "6", self.output_path.name, "n",
            "7",
        ])

        self.assertIn("Save cancelled", output)

        self.assertFalse(self.output_path.exists())

        self.assertEqual(
            self.input_path.read_bytes(), original
        )

    def test_cli_no_overwrite(self):
        self.output_path.write_text(
            "preserve-existing", encoding="utf-8"
        )

        output = self.run_cli([
            "3", str(self.input_path),
            "2", "1", "1", "new-user",
            "6", self.output_path.name,
            "7",
        ])

        self.assertIn("Output file already exists", output)

        self.assertEqual(
            self.output_path.read_text(),
            "preserve-existing",
        )

    def test_cli_ini_mapping(self):
        ini = self.root / "mapping.ini"

        ini.write_text(
            "[mapping]\n"
            "old-user = old-user\n"
            "new-user = ini-user\n"
            "password = synthetic-ini-secret\n",
            encoding="utf-8",
        )

        output = self.run_cli([
            "3", str(self.input_path),
            "3", str(ini),
            "6", self.output_path.name, "y",
        ])

        self.assertNotIn("synthetic-ini-secret", output)

        prepared = load_package(self.output_path)

        for component in ("physical", "organization"):
            access = prepared["components"][component][
                "data"
            ]["devices"][0]["deviceAccess"]

            for prefix in ("cli", "http", "https"):
                self.assertEqual(
                    access[prefix + "Username"], "ini-user"
                )

                self.assertEqual(
                    access[prefix + "Password"],
                    "synthetic-ini-secret",
                )


if __name__ == "__main__":
    unittest.main()
