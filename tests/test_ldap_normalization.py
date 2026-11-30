import unittest
from copy import deepcopy

from cc_vision_import.ldap_permissions import (
    _equivalent,
    build_payload,
)


class LdapNormalizationTests(unittest.TestCase):

    def setUp(self):
        self.source = {
            "objectClassName": "LdapObjectPermission",
            "attributeName": "memberOf",
            "attributeValue": "synthetic-group",
            "requireDeviceLock": True,
            "networkPolicies": [
                {"networkProtectionRuleId": "[ALL]/[ALL]"}
            ],
            "roleGroupPairList": [
                {
                    "groupName": "synthetic-scope",
                    "roleName": "SYSTEM_USER",
                }
            ],
        }

    def test_optional_null_fields_are_equivalent(self):
        destination = deepcopy(self.source)

        destination["networkPolicies"][0].update({
            "managedBy": None,
            "protectedObjectName": None,
            "rsIDSAsnFeedProfile": None,
            "rsIDSNewRulesProfileGeoFeed": None,
            "rsIDSNewRulesProfileTrafficFilters": None,
            "rsIDSWebDDoSProfile": None,
        })

        self.assertTrue(_equivalent(self.source, destination))
        self.assertTrue(_equivalent(destination, self.source))

    def test_non_null_field_remains_significant(self):
        destination = deepcopy(self.source)
        destination["networkPolicies"][0]["protectedObjectName"] = "different"

        self.assertFalse(_equivalent(self.source, destination))

    def test_unknown_null_field_remains_significant(self):
        destination = deepcopy(self.source)
        destination["networkPolicies"][0]["unknownField"] = None

        self.assertFalse(_equivalent(self.source, destination))

    def test_role_scope_difference_remains_significant(self):
        destination = deepcopy(self.source)
        destination["roleGroupPairList"][0]["groupName"] = "[ALL]"

        self.assertFalse(_equivalent(self.source, destination))

    def test_device_lock_difference_remains_significant(self):
        destination = deepcopy(self.source)
        destination["requireDeviceLock"] = False

        self.assertFalse(_equivalent(self.source, destination))

    def test_comparison_preserves_original_payload(self):
        destination = deepcopy(self.source)
        destination["networkPolicies"][0]["protectedObjectName"] = None

        original = deepcopy(destination)

        self.assertTrue(_equivalent(self.source, destination))
        self.assertEqual(destination, original)
        self.assertIn(
            "protectedObjectName",
            build_payload(destination)["networkPolicies"][0],
        )


if __name__ == "__main__":
    unittest.main()
