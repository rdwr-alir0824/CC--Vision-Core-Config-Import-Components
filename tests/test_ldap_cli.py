import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cc_vision_import.ccv import main
from cc_vision_import.files import save_json, load_json
from cc_vision_import.ldap_permissions import LDAP_PATH


class LdapCliTests(unittest.TestCase):

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)
        self.path = self.directory / "ldap.json"

        self.record = {
            "objectClassName": "synthetic-class",
            "attributeName": "memberOf",
            "attributeValue": "CN=test-group,DC=example,DC=test",
            "requireDeviceLock": False,
            "networkPolicies": [],
            "roleGroupPairList": [{
                "groupName": "test-scope",
                "roleName": "test-role",
            }],
        }

        patcher = patch(
            "cc_vision_import.ldap_permissions.ApiClient"
        )

        self.factory = patcher.start()
        self.addCleanup(patcher.stop)

        self.client = (
            self.factory.return_value
            .__enter__.return_value
        )

    def run_menu(self, inputs, live=True):
        values = iter([*inputs, "13"])
        output = []

        with patch.dict("os.environ", {
            "CCV_TRUSTED_CA": "",
            "CCV_ALLOW_INSECURE_TLS_EXCEPTION": "true",
        }):
            result = main(
                ["--interactive-live"] if live else [],
                input_fn=lambda prompt: next(values),
                password_fn=lambda prompt: "synthetic-secret",
                output_fn=output.append,
            )

        self.assertEqual(result, 0)

        text = chr(10).join(output)

        self.assertNotIn("synthetic-secret", text)

        return text

    def test_export_ldap(self):
        self.client.get.return_value = [self.record]

        output = self.run_menu([
            "4", "y", "1",
            "source.example.invalid",
            "operator", "y",
            str(self.path), "y",
        ])

        self.assertEqual(
            load_json(self.path), [self.record]
        )

        self.client.get.assert_called_once_with(LDAP_PATH)
        self.client.post.assert_not_called()

        self.assertIn(
            "LDAP export: SUCCESS; Objects=1", output
        )

    def test_import_ldap(self):
        save_json(self.path, [self.record])

        self.client.get.side_effect = [
            [], [self.record],
        ]

        output = self.run_menu([
            "5", "y", str(self.path), "2",
            "destination.example.invalid",
            "operator", "y", "y", "y",
        ])

        self.client.post.assert_called_once()
        self.assertRegex(output, r"(?m)^  SUCCESS\s+1$")

    def test_declined_creation(self):
        save_json(self.path, [self.record])

        self.client.get.return_value = []

        output = self.run_menu([
            "5", "y", str(self.path), "2",
            "destination.example.invalid",
            "operator", "y", "y", "n",
        ])

        self.client.post.assert_not_called()
        self.assertRegex(output, r"(?m)^  CANCELLED\s+1$")

    def test_offline_blocks_ldap_dispatch(self):
        self.run_menu(["4", "5"], live=False)

        self.factory.assert_not_called()

    def test_invalid_json_returns_to_menu(self):
        self.path.write_text("invalid-json", encoding="utf-8")

        output = self.run_menu([
            "5", "y", str(self.path),
        ])

        self.factory.assert_not_called()
        self.assertIn("LDAP validation failed", output)


if __name__ == "__main__":
    unittest.main()
