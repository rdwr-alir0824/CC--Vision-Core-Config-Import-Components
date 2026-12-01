import json
import tempfile
import unittest

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cc_vision_import import scheduler as engine
from cc_vision_import import scheduler_policies
from cc_vision_import.client import ClientError
from cc_vision_import.scheduler_compatibility import assess_task
from cc_vision_import.scheduler_policies import (
    SchedulerPolicy, policy_for,
)
from cc_vision_import.scheduler_references import reference_issue
from cc_vision_import.scheduler_reconciliation import (
    inventory_snapshot, error_detail,
)


class SchedulerPolicyTests(unittest.TestCase):

    def setUp(self):
        self.task = {
            "name": "synthetic-task",
            "taskType": "SyntheticTask",
            "taskClass": "synthetic.Task",
            "isScheduled": True,
            "devicesList": [],
            "groupNames": [],
            "time": {
                "runAlways": True,
                "minute": "30",
            },
        }

        self.second = deepcopy(self.task)
        self.second["name"] = "second-task"

        self.original = deepcopy(self.task)
        self.original["name"] = "existing-task"
        self.original["ormID"] = "existing-id"

        self.config = SimpleNamespace(
            product="cyber-controller",
            username="synthetic-operator",
        )

        self.policy = SchedulerPolicy(
            product="cyber-controller",
            version="synthetic-version",
            task_type="SyntheticTask",
            evidence="Synthetic test only",
            singleton=True,
        )

        self.rejection_policy = SchedulerPolicy(
            product="cyber-controller",
            version="synthetic-version",
            task_type="SyntheticTask",
            evidence="Synthetic rejection semantics",
            rejection_http_statuses=(409,),
        )

    def test_unknown_cardinality_is_not_blocked(self):
        result = assess_task(
            self.task,
            {"existing-task": self.original},
            {},
        )

        self.assertEqual(result.status, "CREATE")
        self.assertEqual(
            result.reason,
            "candidate_same_type_present_cardinality_unqualified",
        )

    def test_qualified_singleton_conflict(self):
        result = assess_task(
            self.task,
            {"existing-task": self.original},
            {},
            policy=self.policy,
        )

        self.assertEqual(result.status, "TYPE_CONFLICT")

    def test_policy_requires_exact_product_version_and_type(self):
        with patch.object(
            scheduler_policies,
            "QUALIFIED_POLICIES",
            (self.policy,),
        ):
            self.assertIs(
                policy_for(
                    "cyber-controller",
                    "synthetic-version",
                    "SyntheticTask",
                ),
                self.policy,
            )

            self.assertIsNone(policy_for(
                "vision",
                "synthetic-version",
                "SyntheticTask",
            ))

            self.assertIsNone(policy_for(
                "cyber-controller",
                "different-version",
                "SyntheticTask",
            ))

            self.assertIsNone(policy_for(
                "cyber-controller",
                None,
                "SyntheticTask",
            ))

            self.assertIsNone(policy_for(
                "cyber-controller",
                "synthetic-version",
                "OtherTask",
            ))

    def test_competing_singleton_candidates_not_created(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([
                self.task, self.second
            ]))

            with (
                patch.object(engine, "ApiClient") as factory,
                patch.object(
                    scheduler_policies,
                    "QUALIFIED_POLICIES",
                    (self.policy,),
                ),
            ):
                client = factory.return_value.__enter__.return_value
                client.get.return_value = []

                results = engine.import_tasks(
                    self.config,
                    path,
                    destination_version="synthetic-version",
                    assessment_only=False,
                    confirm=lambda plan: True,
                )

                self.assertEqual(
                    [row.status for row in results],
                    ["TYPE_CONFLICT", "TYPE_CONFLICT"],
                )

                client.post.assert_not_called()

    def execute_rejection(
        self, error, after, policies=(), continue_expected=False
    ):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"

            path.write_text(json.dumps([
                self.task, self.second
            ]))

            with (
                patch.object(engine, "ApiClient") as factory,
                patch.object(
                    scheduler_policies,
                    "QUALIFIED_POLICIES",
                    policies,
                ),
            ):
                client = factory.return_value.__enter__.return_value

                before = [self.original]

                client.get.side_effect = [
                    before,
                    before,
                    after,
                    before,
                    [self.original, self.second],
                ]

                client.post.side_effect = [error, None]

                results = engine.import_tasks(
                    self.config,
                    path,
                    destination_version="synthetic-version",
                    assessment_only=False,
                    confirm=lambda plan: True,
                )

                self.assertEqual(
                    client.post.call_count,
                    2 if continue_expected else 1,
                )

                return results

    def test_qualified_rejection_can_continue(self):
        results = self.execute_rejection(
            ClientError("http_error", status=409),
            [self.original],
            policies=(self.rejection_policy,),
            continue_expected=True,
        )

        self.assertEqual(
            [row.status for row in results],
            ["REJECTED", "SUCCESS"],
        )

        self.assertIn("http=409", results[0].reason)

    def test_unqualified_rejection_stops_import(self):
        results = self.execute_rejection(
            ClientError("http_error", status=409),
            [self.original],
        )

        self.assertEqual(
            [row.status for row in results],
            ["FAILED", "NOT_ATTEMPTED"],
        )

        self.assertIn(
            "policy_unqualified",
            results[0].reason,
        )

    def test_rejection_with_existing_task_change_stops(self):
        changed = deepcopy(self.original)
        changed["time"]["minute"] = "45"

        results = self.execute_rejection(
            ClientError("http_error", status=409),
            [changed],
            policies=(self.rejection_policy,),
        )

        self.assertEqual(
            [row.status for row in results],
            ["FAILED", "NOT_ATTEMPTED"],
        )

        self.assertIn(
            "inventory_changed",
            results[0].reason,
        )

    def test_rejection_with_created_task_stops(self):
        results = self.execute_rejection(
            ClientError("http_error", status=409),
            [self.original, self.task],
            policies=(self.rejection_policy,),
        )

        self.assertEqual(
            [row.status for row in results],
            ["FAILED", "NOT_ATTEMPTED"],
        )

        self.assertIn(
            "task_present",
            results[0].reason,
        )

    def test_indeterminate_write_stops_import(self):
        results = self.execute_rejection(
            ClientError(
                "indeterminate_write_outcome",
                indeterminate=True,
            ),
            [self.original],
            policies=(self.rejection_policy,),
        )

        self.assertEqual(
            [row.status for row in results],
            ["FAILED", "NOT_ATTEMPTED"],
        )

        self.assertIn(
            "indeterminate=true",
            results[0].reason,
        )

    def test_authentication_failure_stops_import(self):
        results = self.execute_rejection(
            ClientError(
                "authentication_rejection",
                status=401,
            ),
            [self.original],
            policies=(self.rejection_policy,),
        )

        self.assertEqual(
            [row.status for row in results],
            ["FAILED", "NOT_ATTEMPTED"],
        )

    def test_reconciliation_read_failure_stops(self):
        results = self.execute_rejection(
            ClientError("http_error", status=409),
            ClientError("timeout"),
            policies=(self.rejection_policy,),
        )

        self.assertEqual(
            [row.status for row in results],
            ["FAILED", "NOT_ATTEMPTED"],
        )

        self.assertIn(
            "readback_unconfirmed",
            results[0].reason,
        )

    def test_integrated_guard_blocks_existing_unqualified_type(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task]))

            with patch.object(engine, "ApiClient") as factory:
                client = factory.return_value.__enter__.return_value
                client.get.return_value = [self.original]

                results = engine.import_tasks(
                    self.config,
                    path,
                    assessment_only=False,
                    cardinality_overrides=set(),
                    confirm=lambda plan: True,
                )

                self.assertEqual(results[0].status, "TYPE_CONFLICT")
                client.post.assert_not_called()

    def test_integrated_guard_detects_new_prewrite_type(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task]))

            with patch.object(engine, "ApiClient") as factory:
                client = factory.return_value.__enter__.return_value
                client.get.side_effect = [
                    [],
                    [self.original],
                ]

                results = engine.import_tasks(
                    self.config,
                    path,
                    assessment_only=False,
                    cardinality_overrides=set(),
                    confirm=lambda plan: True,
                )

                self.assertEqual(results[0].status, "TYPE_CONFLICT")
                client.post.assert_not_called()

    def test_integrated_guard_permits_explicit_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task]))

            with patch.object(engine, "ApiClient") as factory:
                client = factory.return_value.__enter__.return_value
                client.get.side_effect = [
                    [self.original],
                    [self.original],
                    [self.original, self.task],
                ]

                results = engine.import_tasks(
                    self.config,
                    path,
                    assessment_only=False,
                    cardinality_overrides={
                        self.task["name"].casefold()
                    },
                    confirm=lambda plan: True,
                )

                self.assertEqual(results[0].status, "SUCCESS")
                client.post.assert_called_once()

    def test_integrated_guard_allows_same_approved_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task, self.second]))

            with patch.object(engine, "ApiClient") as factory:
                client = factory.return_value.__enter__.return_value
                client.get.side_effect = [
                    [],
                    [],
                    [self.task],
                    [self.task],
                    [self.task, self.second],
                ]

                results = engine.import_tasks(
                    self.config,
                    path,
                    assessment_only=False,
                    cardinality_overrides=set(),
                    confirm=lambda plan: True,
                )

                self.assertEqual(
                    [row.status for row in results],
                    ["SUCCESS", "SUCCESS"],
                )
                self.assertEqual(client.post.call_count, 2)

    def test_snapshot_preserves_identity(self):
        changed = deepcopy(self.original)
        changed["ormID"] = "replacement-id"

        self.assertNotEqual(
            inventory_snapshot({"existing-task": self.original}),
            inventory_snapshot({"existing-task": changed}),
        )

    def test_snapshot_ignores_volatile_state(self):
        changed = deepcopy(self.original)
        changed["taskStatus"] = {"status": "changed"}
        changed["jobstatus"] = "changed"
        changed["previousFeedMd5"] = "synthetic-new-hash"

        self.assertEqual(
            inventory_snapshot({"existing-task": self.original}),
            inventory_snapshot({"existing-task": changed}),
        )

    def test_error_diagnostics_do_not_expose_raw_values(self):
        detail = error_detail(
            ClientError(
                "synthetic-sensitive-value",
                status=400,
            )
        )

        self.assertNotIn(
            "synthetic-sensitive-value",
            detail,
        )

        self.assertIn("unclassified_api_error", detail)

    def test_reference_diagnostics(self):
        payload = deepcopy(self.task)
        payload["devicesList"] = ["device-one"]

        device = {
            "name": "device-one",
            "managementIp": "192.0.2.10",
            "type": "DefensePro",
            "id": "synthetic-id",
        }

        self.assertEqual(
            reference_issue(payload, {}),
            ("UNRESOLVED", "destination_device_missing"),
        )

        self.assertEqual(
            reference_issue(
                payload,
                {"device-one": [device, device]},
            ),
            ("UNRESOLVED", "destination_device_ambiguous"),
        )

        changed = deepcopy(device)
        changed["managementIp"] = "192.0.2.20"

        self.assertEqual(
            reference_issue(
                payload,
                {"device-one": [changed]},
                {"device-one": [device]},
            ),
            ("CONFLICT", "device_management_ip_mismatch"),
        )


if __name__ == "__main__":
    unittest.main()
