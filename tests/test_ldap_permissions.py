import unittest

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cc_vision_import.files import load_json, save_json

from cc_vision_import.ldap_permissions import (
    LDAP_PATH,
    LdapError,
    build_payload,
    validate_permissions,
    inspect_permissions,
    export_permissions,
    import_permissions,
)


class LdapPermissionTests(unittest.TestCase):

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = (
            Path(self.temp.name) / "permissions.json"
        )

        self.record = {
            "objectClassName": "synthetic-class",
            "attributeName": "memberOf",
            "attributeValue": "CN=synthetic-group,DC=example,DC=test",
            "requireDeviceLock": False,
            "networkPolicies": [],
            "roleGroupPairList": [{
                "groupName": "synthetic-scope",
                "roleName": "synthetic-role",
                "ormID": "server-generated-id",
            }],
            "ormID": "source-generated-id",
        }

        save_json(self.path, [self.record])

        patcher = patch(
            "cc_vision_import.ldap_permissions.ApiClient"
        )

        self.factory = patcher.start()
        self.addCleanup(patcher.stop)

        self.client = (
            self.factory.return_value
            .__enter__.return_value
        )

    def test_payload_preserves_permissions(self):
        original = deepcopy(self.record)

        payload = build_payload(self.record)

        self.assertFalse(payload["requireDeviceLock"])

        self.assertEqual(
            payload["roleGroupPairList"],
            [{
                "groupName": "synthetic-scope",
                "roleName": "synthetic-role",
            }],
        )

        self.assertNotIn("ormID", payload)
        self.assertEqual(self.record, original)

    def test_export_preserves_native_response(self):
        self.client.get.return_value = [self.record]

        count = export_permissions(
            None,
            self.path,
        )

        self.assertEqual(count, 1)
        self.assertEqual(load_json(self.path), [self.record])

        self.client.get.assert_called_once_with(LDAP_PATH)
        self.client.post.assert_not_called()

    def test_offline_inspection(self):
        self.assertEqual(inspect_permissions(self.path), 1)

        self.factory.assert_not_called()

    def test_import_creates_and_verifies(self):
        self.client.get.side_effect = [
            [],
            [self.record],
        ]

        result = import_permissions(
            None,
            self.path,
            confirm=lambda plan: True,
        )

        self.assertEqual(result[0].status, "SUCCESS")

        self.client.post.assert_called_once_with(
            LDAP_PATH,
            build_payload(self.record),
            expect_json=False,
        )

    def test_equivalent_existing_permission_is_skipped(self):
        self.client.get.return_value = [self.record]

        result = import_permissions(
            None,
            self.path,
            confirm=lambda plan: True,
        )

        self.assertEqual(result[0].status, "SKIPPED")

        self.client.post.assert_not_called()

    def test_conflict_does_not_overwrite(self):
        existing = deepcopy(self.record)

        existing["roleGroupPairList"][0]["groupName"] = (
            "different-scope"
        )

        self.client.get.return_value = [existing]

        result = import_permissions(
            None,
            self.path,
            confirm=lambda plan: True,
        )

        self.assertEqual(result[0].status, "CONFLICT")

        self.client.post.assert_not_called()

    def test_cancelled_import(self):
        self.client.get.return_value = []

        result = import_permissions(
            None,
            self.path,
            confirm=lambda plan: False,
        )

        self.assertEqual(result[0].status, "CANCELLED")

        self.client.post.assert_not_called()

    def test_duplicate_groups_are_rejected(self):
        with self.assertRaises(LdapError):
            validate_permissions([
                self.record,
                deepcopy(self.record),
            ])

    def test_missing_locking_setting_defaults_to_true(self):
        del self.record["requireDeviceLock"]

        save_json(self.path, [self.record])

        self.client.get.side_effect = [
            [],
            [self.record],
        ]

        result = import_permissions(
            None,
            self.path,
            confirm=lambda plan: True,
        )

        self.assertEqual(result[0].status, "SUCCESS")

        payload = self.client.post.call_args.args[1]

        self.assertIs(payload["requireDeviceLock"], True)

        self.assertNotIn(
            "requireDeviceLock",
            load_json(self.path)[0],
        )

    def test_invalid_explicit_locking_setting_is_rejected(self):
        for value in (None, "true", 1, []):
            with self.subTest(value=value):
                self.record["requireDeviceLock"] = value

                with self.assertRaises(LdapError):
                    build_payload(self.record)

        self.factory.assert_not_called()

    def test_unconfirmed_write_is_not_retried(self):
        self.client.get.side_effect = [
            [],
            [],
        ]

        result = import_permissions(
            None,
            self.path,
            confirm=lambda plan: True,
        )

        self.assertEqual(result[0].status, "FAILED")

        self.client.post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
