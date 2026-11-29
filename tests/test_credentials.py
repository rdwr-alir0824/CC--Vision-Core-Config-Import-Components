import unittest
from copy import deepcopy

from cc_vision_import.credentials import (
    CredentialError,
    CredentialRule,
    discover_usernames,
    transform_credentials,
)


class CredentialTransformationTests(unittest.TestCase):

    def setUp(self):
        self.data = {
            "source_root": {
                "id": "synthetic-root",
                "name": "Synthetic Root",
            },
            "sites": [{
                "id": "synthetic-site",
                "name": "Synthetic Site",
            }],
            "devices": [{
                "id": "synthetic-device",
                "name": "Synthetic Device",
                "type": "synthetic-model",
                "managementIp": "192.0.2.10",
                "parentOrmID": "synthetic-site",
                "deviceAccess": {
                    "cliUsername": "old-operator",
                    "cliPassword": "original-cli-secret",
                    "httpUsername": "old-operator",
                    "httpPassword": "original-http-secret",
                    "httpsUsername": "other-operator",
                    "httpsPassword": "original-https-secret",
                    "snmpV3Username": "old-snmp",
                    "snmpV3AuthenticationPassword": "original-auth",
                    "snmpV3PrivacyPassword": "original-privacy",
                    "cliPort": 22,
                    "description": "Unchanged metadata",
                },
            }],
        }

    def test_discover_usernames(self):
        inventory = discover_usernames(self.data)

        self.assertEqual(
            inventory["CLI"],
            {"old-operator": 1},
        )

        self.assertEqual(
            inventory["SNMPv3"],
            {"old-snmp": 1},
        )

        self.assertNotIn(
            "original-cli-secret",
            repr(inventory),
        )

    def test_cli_replacement(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "CLI",
                "old-operator",
                "new-operator",
                ("replacement-secret",),
            ),
        ])

        access = result.configuration[
            "devices"
        ][0]["deviceAccess"]

        self.assertEqual(
            access["cliUsername"], "new-operator"
        )

        self.assertEqual(
            access["cliPassword"], "replacement-secret"
        )

        self.assertEqual(result.changed_devices, 1)
        self.assertEqual(result.changed_protocols, 1)

    def test_independent_protocol_selection(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "CLI", "old-operator",
                "new-operator", ("new-secret",),
            ),
        ])

        access = result.configuration[
            "devices"
        ][0]["deviceAccess"]

        self.assertEqual(
            access["httpUsername"], "old-operator"
        )

        self.assertEqual(
            access["httpPassword"],
            "original-http-secret",
        )

    def test_grouped_cli_http_https_replacement(self):
        rules = [
            CredentialRule(
                protocol,
                "old-operator",
                "replacement-operator",
                ("replacement-secret",),
            )
            for protocol in ("CLI", "HTTP", "HTTPS")
        ]

        result = transform_credentials(
            self.data, rules
        )

        self.assertEqual(result.changed_devices, 1)
        self.assertEqual(result.changed_protocols, 2)

        self.assertEqual(
            result.unmatched_rules,
            (("HTTPS", "old-operator"),),
        )

    def test_snmpv3_independent_passwords(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "SNMPv3",
                "old-snmp",
                "new-snmp",
                (
                    "authentication,with,commas",
                    "privacy%with%symbols",
                ),
            ),
        ])

        access = result.configuration[
            "devices"
        ][0]["deviceAccess"]

        self.assertEqual(
            access["snmpV3Username"], "new-snmp"
        )

        self.assertEqual(
            access["snmpV3AuthenticationPassword"],
            "authentication,with,commas",
        )

        self.assertEqual(
            access["snmpV3PrivacyPassword"],
            "privacy%with%symbols",
        )

    def test_original_configuration_is_preserved(self):
        original = deepcopy(self.data)

        transform_credentials(self.data, [
            CredentialRule(
                "CLI", "old-operator",
                "new-operator", ("new-secret",),
            ),
        ])

        self.assertEqual(self.data, original)

    def test_unrelated_configuration_is_preserved(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "CLI", "old-operator",
                "new-operator", ("new-secret",),
            ),
        ])

        self.assertEqual(
            result.configuration["sites"],
            self.data["sites"],
        )

        self.assertEqual(
            result.configuration["source_root"],
            self.data["source_root"],
        )

        access = result.configuration[
            "devices"
        ][0]["deviceAccess"]

        self.assertEqual(access["cliPort"], 22)

        self.assertEqual(
            access["description"],
            "Unchanged metadata",
        )

    def test_duplicate_mapping_is_rejected(self):
        rule = CredentialRule(
            "CLI", "old-operator",
            "new-operator", ("new-secret",),
        )

        with self.assertRaises(CredentialError):
            transform_credentials(
                self.data, [rule, rule]
            )

    def test_incomplete_snmp_mapping_is_rejected(self):
        with self.assertRaises(CredentialError):
            CredentialRule(
                "SNMPv3",
                "old-snmp",
                "new-snmp",
                ("only-one-password",),
            )

    def test_missing_matched_password_field(self):
        del self.data["devices"][0][
            "deviceAccess"
        ]["cliPassword"]

        with self.assertRaises(CredentialError):
            transform_credentials(self.data, [
                CredentialRule(
                    "CLI", "old-operator",
                    "new-operator", ("new-secret",),
                ),
            ])

    def test_malformed_configuration(self):
        with self.assertRaises(CredentialError):
            transform_credentials(
                {"devices": "invalid"}, []
            )

    def test_no_matching_username(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "CLI", "nonexistent-operator",
                "new-operator", ("new-secret",),
            ),
        ])

        self.assertEqual(result.changed_devices, 0)
        self.assertEqual(result.configuration, self.data)

    def test_password_only_replacement(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "CLI", "old-operator",
                "old-operator", ("new-secret",),
            ),
        ])

        self.assertEqual(result.changed_devices, 1)

    def test_identical_values_are_not_counted_as_changes(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "CLI", "old-operator",
                "old-operator",
                ("original-cli-secret",),
            ),
        ])

        self.assertEqual(result.changed_devices, 0)
        self.assertEqual(result.unmatched_rules, ())

    def test_rules_do_not_cascade(self):
        result = transform_credentials(self.data, [
            CredentialRule(
                "CLI", "old-operator",
                "intermediate", ("first-secret",),
            ),
            CredentialRule(
                "CLI", "intermediate",
                "final-operator", ("second-secret",),
            ),
        ])

        access = result.configuration[
            "devices"
        ][0]["deviceAccess"]

        self.assertEqual(
            access["cliUsername"], "intermediate"
        )

    def test_preview_does_not_expose_passwords(self):
        rule = CredentialRule(
            "CLI", "old-operator",
            "new-operator", ("private-test-secret",),
        )

        result = transform_credentials(
            self.data, [rule]
        )

        self.assertNotIn(
            "private-test-secret", repr(rule)
        )

        self.assertNotIn(
            "private-test-secret", repr(result)
        )

        self.assertNotIn(
            "original-cli-secret", repr(result)
        )


from pathlib import Path
from tempfile import TemporaryDirectory

from cc_vision_import.credentials import load_ini_rules


class CredentialIniTests(unittest.TestCase):

    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

        self.path = (
            Path(self.temporary.name) / "mappings.ini"
        )

    def load(self, content, kind="cli", encoding="utf-8"):
        self.path.write_text(
            content,
            encoding=encoding,
        )

        return load_ini_rules(self.path, kind)

    def test_multiple_grouped_cli_mappings(self):
        rules = self.load("""
[first]
old-user = operator-a
new-user = operator-b
password = synthetic-secret-a

[second]
old-user = administrator-a
new-user = administrator-b
password = synthetic-secret-b
""")

        self.assertEqual(len(rules), 6)

        self.assertEqual(
            {rule.protocol for rule in rules},
            {"CLI", "HTTP", "HTTPS"},
        )

        self.assertEqual(
            {rule.old_username for rule in rules},
            {"operator-a", "administrator-a"},
        )

    def test_snmpv3_preserves_special_characters(self):
        rules = self.load("""
[snmp]
old-user = old-snmp
new-user = new-snmp
auth-password = auth,with,commas
privacy-password = privacy%with#symbols;123
""", kind="snmpv3")

        self.assertEqual(len(rules), 1)

        self.assertEqual(
            rules[0].passwords,
            (
                "auth,with,commas",
                "privacy%with#symbols;123",
            ),
        )

        self.assertNotIn(
            "auth,with,commas",
            repr(rules),
        )

    def test_windows_utf8_bom_and_uppercase_keys(self):
        rules = self.load("""
[mapping]
OLD-USER = operator-a
NEW-USER = operator-b
PASSWORD = synthetic%secret
""", encoding="utf-8-sig")

        self.assertEqual(len(rules), 3)

        self.assertEqual(
            rules[0].passwords,
            ("synthetic%secret",),
        )

    def test_missing_cli_password(self):
        with self.assertRaises(CredentialError):
            self.load("""
[mapping]
old-user = operator-a
new-user = operator-b
""")

    def test_incomplete_snmpv3_mapping(self):
        with self.assertRaises(CredentialError):
            self.load("""
[mapping]
old-user = snmp-a
new-user = snmp-b
auth-password = synthetic-auth
""", kind="snmpv3")

    def test_duplicate_old_username(self):
        with self.assertRaises(CredentialError):
            self.load("""
[first]
old-user = operator-a
new-user = operator-b
password = synthetic-secret-a

[second]
old-user = operator-a
new-user = operator-c
password = synthetic-secret-b
""")

    def test_duplicate_ini_option(self):
        with self.assertRaises(CredentialError):
            self.load("""
[mapping]
old-user = operator-a
new-user = operator-b
password = synthetic-secret-a
password = synthetic-secret-b
""")

    def test_inherited_default_values_are_rejected(self):
        with self.assertRaises(CredentialError):
            self.load("""
[DEFAULT]
password = inherited-secret

[mapping]
old-user = operator-a
new-user = operator-b
""")

    def test_unexpected_fields_are_rejected(self):
        with self.assertRaises(CredentialError):
            self.load("""
[mapping]
old-user = operator-a
new-user = operator-b
password = synthetic-secret
unexpected = unsupported
""")

    def test_malformed_ini_error_does_not_expose_secret(self):
        with self.assertRaises(CredentialError) as caught:
            self.load("password = private-test-secret")

        self.assertNotIn(
            "private-test-secret",
            str(caught.exception),
        )

    def test_missing_ini_file(self):
        with self.assertRaises(CredentialError):
            load_ini_rules(self.path, "cli")

    def test_empty_ini_file(self):
        with self.assertRaises(CredentialError):
            self.load("# No credential mappings")


if __name__ == "__main__":
    unittest.main()
