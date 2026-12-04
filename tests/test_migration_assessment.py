import tempfile
import unittest

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cc_vision_import import migration_assessment as engine
from cc_vision_import.client import ClientError
from cc_vision_import.migration_package import (
    create_package, save_package,
)


class MigrationAssessmentTests(unittest.TestCase):

    def setUp(self):
        self.root = {
            "id": "source-root",
            "name": "Source",
        }

        self.target_root = {
            "id": "target-root",
            "name": "Destination",
        }

        self.site = {
            "id": "source-site",
            "name": "synthetic-site",
            "parentOrmID": self.root["id"],
            "parent_site_name": self.root["name"],
        }

        self.device = {
            "id": "source-device",
            "name": "synthetic-device",
            "type": "DefensePro",
            "managementIp": "192.0.2.10",
            "parentOrmID": self.site["id"],
            "deviceAccess": {
                "password": "synthetic-secret",
            },
        }

        self.task = {
            "name": "synthetic-task",
            "taskType": "SyntheticTask",
            "taskClass": "synthetic.Task",
            "isScheduled": True,
            "devicesList": ["synthetic-device"],
            "groupNames": [],
            "time": {"runAlways": True},
        }

        self.ldap = {
            "objectClassName": "synthetic-class",
            "attributeName": "cn",
            "attributeValue": "synthetic-group",
            "requireDeviceLock": True,
            "networkPolicies": [],
            "roleGroupPairList": [],
        }

        self.config = SimpleNamespace(
            product="cyber-controller",
            username="synthetic-operator",
        )

    def source_tree(self):
        return (
            self.root,
            [self.site],
            [self.device],
        )

    def empty_destination(self):
        return self.target_root, [], []

    def identity(self, record):
        return {
            field: record[field]
            for field in engine.IDENTITY_FIELDS
        }

    def test_missing_site_and_dependent_device(self):
        rows, candidates = engine.assess_tree(
            "organization",
            self.source_tree(),
            self.empty_destination(),
        )

        self.assertEqual(
            [row.status for row in rows],
            ["CREATE", "DEPENDENCY_PENDING"],
        )

        self.assertEqual(
            candidates,
            [self.identity(self.device)],
        )

    def test_existing_site_and_missing_device(self):
        target_site = deepcopy(self.site)
        target_site["id"] = "target-site"
        target_site["parentOrmID"] = self.target_root["id"]

        rows, candidates = engine.assess_tree(
            "organization",
            self.source_tree(),
            (self.target_root, [target_site], []),
        )

        self.assertEqual(
            [row.status for row in rows],
            ["SKIPPED", "CREATE"],
        )

    def test_existing_device_wrong_placement_conflict(self):
        target_device = deepcopy(self.device)
        target_device["parentOrmID"] = self.target_root["id"]

        rows, candidates = engine.assess_tree(
            "organization",
            self.source_tree(),
            (
                self.target_root,
                [],
                [target_device],
            ),
        )

        self.assertEqual(rows[1].status, "CONFLICT")
        self.assertEqual(candidates, [])

    def test_projected_device_is_not_actual_inventory(self):
        actual = {}

        projected = engine.projected_device_index(
            actual,
            [self.identity(self.device)],
        )

        self.assertIn("synthetic-device", projected)
        self.assertEqual(actual, {})

    def test_ambiguous_candidates_not_projected(self):
        first = self.identity(self.device)
        second = deepcopy(first)
        second["id"] = "another-device"

        self.assertEqual(
            engine.projected_device_index(
                {},
                [first, second],
            ),
            {},
        )

    def test_scheduler_dependency_pending(self):
        identity = self.identity(self.device)

        source = engine.index_devices([identity])

        projected = engine.projected_device_index(
            {},
            [identity],
        )

        rows = engine.assess_scheduler(
            [self.task],
            source,
            [],
            {},
            projected,
            product="cyber-controller",
        )

        self.assertEqual(
            rows[0].status,
            "DEPENDENCY_PENDING",
        )

    def test_scheduler_missing_reference_stays_unresolved(self):
        rows = engine.assess_scheduler(
            [self.task],
            engine.index_devices([
                self.identity(self.device)
            ]),
            [],
            {},
            {},
            product="cyber-controller",
        )

        self.assertEqual(
            rows[0].status,
            "UNRESOLVED",
        )

    def test_scheduler_policy_mapping_not_bypassed(self):
        task = deepcopy(self.task)
        task["networkPolicies"] = [
            {"deviceId": "synthetic-id"}
        ]

        identity = self.identity(self.device)

        rows = engine.assess_scheduler(
            [task],
            engine.index_devices([identity]),
            [],
            {},
            engine.index_devices([identity]),
            product="cyber-controller",
        )

        self.assertEqual(
            rows[0].status,
            "UNSUPPORTED",
        )

    def test_ldap_existing_permission(self):
        rows = engine.assess_ldap(
            [self.ldap],
            [self.ldap],
        )

        self.assertEqual(rows[0].status, "SKIPPED")

    def test_ldap_configuration_conflict(self):
        target = deepcopy(self.ldap)
        target["requireDeviceLock"] = False

        rows = engine.assess_ldap(
            [self.ldap],
            [target],
        )

        self.assertEqual(rows[0].status, "CONFLICT")

    def test_ldap_roles_require_review(self):
        record = deepcopy(self.ldap)

        record["roleGroupPairList"] = [{
            "groupName": "synthetic-role-group",
            "roleName": "synthetic-role",
        }]

        rows = engine.assess_ldap([record], [])

        self.assertEqual(
            rows[0].status,
            "REVIEW_REQUIRED",
        )

    def make_package(self, directory):
        path = Path(directory) / "migration.json"

        package = create_package(
            {
                "organization": {
                    "source_root": self.root,
                    "sites": [self.site],
                    "devices": [self.device],
                },
                "ldap": [self.ldap],
                "scheduler": {
                    "format": "ccv-core-scheduler",
                    "schema_version": "1.0",
                    "tasks": [self.task],
                    "references": {
                        "devices": [
                            self.identity(self.device)
                        ],
                    },
                },
            },
            source_product="vision",
            application_version="0.8.1",
        )

        save_package(path, package)

        return path

    def test_integrated_assessment_authorizes_get_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_package(directory)

            with (
                patch.object(engine, "ApiClient") as factory,
                patch.object(
                    engine,
                    "_destination_rows",
                    return_value=self.empty_destination(),
                ),
            ):
                client = factory.return_value.__enter__.return_value
                client.get.return_value = []

                report = engine.assess_migration_package(
                    self.config,
                    path,
                )

                self.assertTrue(report["assessment_only"])
                self.assertEqual(report["application_version"], "1.0.0")
                self.assertTrue(report["requires_revalidation"])
                self.assertEqual(report["configuration_writes"], 0)

                operations = factory.call_args.kwargs[
                    "operations"
                ]

                self.assertTrue(all(
                    method == engine.HttpMethod.GET
                    for method, _ in operations
                ))

                client.post.assert_not_called()
                client.put.assert_not_called()

                self.assertEqual(
                    report["counts"],
                    {
                        "CREATE": 2,
                        "DEPENDENCY_PENDING": 2,
                    },
                )

                self.assertNotIn(
                    "synthetic-secret",
                    str(report),
                )

    def test_invalid_package_prevents_api_access(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("{}")

            with patch.object(engine, "ApiClient") as factory:
                with self.assertRaises(
                    engine.MigrationAssessmentError
                ):
                    engine.assess_migration_package(
                        self.config,
                        path,
                    )

                factory.assert_not_called()

    def test_api_failure_is_sanitized(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_package(directory)

            with patch.object(engine, "ApiClient") as factory:
                factory.side_effect = ClientError(
                    "synthetic-sensitive-error"
                )

                with self.assertRaises(
                    engine.MigrationAssessmentError
                ) as caught:
                    engine.assess_migration_package(
                        self.config,
                        path,
                    )

                self.assertNotIn(
                    "synthetic-sensitive-error",
                    str(caught.exception),
                )


if __name__ == "__main__":
    unittest.main()
