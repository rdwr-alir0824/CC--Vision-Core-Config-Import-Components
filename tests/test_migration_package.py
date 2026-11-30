import tempfile
import unittest

from copy import deepcopy
from pathlib import Path

from cc_vision_import.migration_manifest import (
    PackageError, sha256_json,
)

from cc_vision_import.migration_package import (
    create_package, validate_package, save_package,
    load_package, package_summary,
)


class MigrationPackageTests(unittest.TestCase):

    def setUp(self):
        self.components = {
            "physical": {
                "sites": [],
                "devices": [],
            },
            "organization": {
                "sites": [{"name": "synthetic-site"}],
                "devices": [{
                    "name": "synthetic-device",
                    "password": "synthetic-secret",
                }],
            },
            "ldap": [
                {"name": "synthetic-permission"},
            ],
            "scheduler": {
                "format": "ccv-core-scheduler",
                "schema_version": "1.0",
                "tasks": [{"name": "synthetic-task"}],
                "references": {
                    "devices": [],
                },
            },
        }

    def package(self, components=None):
        return create_package(
            self.components if components is None else components,
            source_product="vision",
            source_version="synthetic-version",
            application_version="0.8.0",
        )

    def test_complete_package(self):
        package = self.package()

        validate_package(package)

        self.assertEqual(
            len(package["components"]), 4
        )

    def test_selective_package(self):
        package = self.package({
            "ldap": self.components["ldap"]
        })

        self.assertEqual(
            list(package["components"]), ["ldap"]
        )

    def test_cyber_controller_source(self):
        package = create_package(
            self.components,
            source_product="cyber-controller",
            application_version="0.8.0",
        )

        self.assertEqual(
            package["manifest"]["source"]["product"],
            "cyber-controller",
        )

        self.assertIsNone(
            package["manifest"]["source"]["version"]
        )

    def test_empty_package_rejected(self):
        with self.assertRaises(PackageError):
            self.package({})

    def test_unknown_component_rejected(self):
        with self.assertRaises(PackageError):
            self.package({"unknown": []})

    def test_invalid_source_product_rejected(self):
        with self.assertRaises(PackageError):
            create_package(
                self.components,
                source_product="unknown",
                application_version="0.8.0",
            )

    def test_invalid_object_component_rejected(self):
        with self.assertRaises(PackageError):
            self.package({"physical": []})

    def test_invalid_ldap_component_rejected(self):
        with self.assertRaises(PackageError):
            self.package({"ldap": {}})

    def test_native_scheduler_rejected(self):
        with self.assertRaises(PackageError):
            self.package({"scheduler": []})

    def test_scheduler_inventory_required(self):
        data = deepcopy(self.components["scheduler"])
        del data["references"]

        with self.assertRaises(PackageError):
            self.package({"scheduler": data})

    def test_component_data_preserved(self):
        original = deepcopy(self.components)
        package = self.package()

        for name, data in original.items():
            self.assertEqual(
                package["components"][name]["data"],
                data,
            )

        self.assertEqual(self.components, original)

    def test_package_does_not_alias_input(self):
        package = self.package()

        self.components["organization"]["devices"].clear()

        self.assertEqual(
            len(package["components"]["organization"]["data"]["devices"]),
            1,
        )

    def test_component_tampering_detected(self):
        package = self.package()

        package["components"]["ldap"]["data"][0]["name"] = (
            "modified"
        )

        with self.assertRaises(PackageError):
            validate_package(package)

    def test_manifest_tampering_detected(self):
        package = self.package()

        package["manifest"]["source"]["version"] = "changed"

        with self.assertRaises(PackageError):
            validate_package(package)

    def test_component_removal_detected(self):
        package = self.package()
        del package["components"]["ldap"]

        with self.assertRaises(PackageError):
            validate_package(package)

    def test_recomputed_component_hash_not_sufficient(self):
        package = self.package()
        entry = package["components"]["ldap"]

        entry["data"].append({"name": "modified"})
        entry["sha256"] = sha256_json(entry["data"])

        with self.assertRaises(PackageError):
            validate_package(package)

    def test_unknown_schema_rejected(self):
        package = self.package()
        package["schema_version"] = "99.0"

        with self.assertRaises(PackageError):
            validate_package(package)

    def test_hash_independent_of_key_order(self):
        self.assertEqual(
            sha256_json({"a": 1, "b": 2}),
            sha256_json({"b": 2, "a": 1}),
        )

    def test_nonfinite_json_rejected(self):
        with self.assertRaises(PackageError):
            self.package({"ldap": [{"value": float("nan")}]})

    def test_summary_excludes_credentials(self):
        summary = package_summary(self.package())

        self.assertTrue(summary["integrity_verified"])

        self.assertNotIn(
            "synthetic-secret", str(summary)
        )

    def test_save_and_load_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "package.json"
            package = self.package()

            save_package(path, package)

            self.assertEqual(
                load_package(path), package
            )

    def test_existing_package_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "package.json"
            path.write_bytes(b"original")

            with self.assertRaises(PackageError):
                save_package(path, self.package())

            self.assertEqual(
                path.read_bytes(), b"original"
            )

    def test_load_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "package.json"
            save_package(path, self.package())

            with self.assertRaises(PackageError):
                load_package(path, max_bytes=16)

    def test_save_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "package.json"

            with self.assertRaises(PackageError):
                save_package(
                    path, self.package(), max_bytes=16
                )

            self.assertFalse(path.exists())
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_malformed_file_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "package.json"
            path.write_text("not-valid-json")

            with self.assertRaises(PackageError):
                load_package(path)

    def test_unique_package_identities(self):
        first = self.package()
        second = self.package()

        self.assertNotEqual(
            first["manifest"]["package_id"],
            second["manifest"]["package_id"],
        )


if __name__ == "__main__":
    unittest.main()
