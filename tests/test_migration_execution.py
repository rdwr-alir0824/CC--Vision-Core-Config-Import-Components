import tempfile
import unittest

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cc_vision_import import migration_execution as engine
from cc_vision_import import migration_assessment as assessment
from cc_vision_import import objects
from cc_vision_import.client import ClientError
from cc_vision_import.files import save_json
from cc_vision_import.migration_package import (
    create_package, save_package,
)
from cc_vision_import.objects import (
    ImportResult, ObjectImportResult,
)
from cc_vision_import.scheduler_compatibility import SchedulerResult


class MigrationExecutionTests(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)
        self.path = self.root / "migration.json"

        self.config = SimpleNamespace(
            product="cyber-controller",
            origin="https://destination.example.invalid",
            username="synthetic-operator",
        )

        self.tree = {
            "source_root": {"id": "source-root", "name": "Source"},
            "sites": [{
                "id": "site-one",
                "name": "Synthetic Site",
                "parentOrmID": "source-root",
                "parent_site_name": "Source",
            }],
            "devices": [],
        }

        scheduler = {
            "format": "ccv-core-scheduler",
            "schema_version": "1.0",
            "references": {"devices": []},
            "tasks": [
                {
                    "name": name,
                    "taskType": "SyntheticTask",
                    "taskClass": "synthetic.Task",
                    "isScheduled": True,
                    "devicesList": [],
                    "groupNames": [],
                    "time": {"runAlways": True},
                }
                for name in ("task-one", "blocked-task")
            ],
        }

        package = create_package(
            {
                "organization": self.tree,
                "scheduler": scheduler,
            },
            source_product="vision",
            application_version="0.8.2",
        )

        save_package(self.path, package)

        self.report = {
            "package_sha256": package["sha256"],
            "destination_product": self.config.product,
            "destination_origin": self.config.origin,
            "destination_version": None,
            "destination_roots": {
                "Organization": {
                    "id": "target-root",
                    "name": "Destination",
                },
            },
            "creator_reassignment_authorized": False,
            "results": [
                {
                    "component": component,
                    "object_type": kind,
                    "identity": identity,
                    "name": identity,
                    "status": status,
                    "reason": "synthetic",
                }
                for component, kind, identity, status in (
                    ("organization", "Site", "site-one", "CREATE"),
                    ("scheduler", "Task", "task-one", "DEPENDENCY_PENDING"),
                    ("scheduler", "Task", "blocked-task", "UNSUPPORTED"),
                )
            ],
        }

        self.after = deepcopy(self.report)
        self.after["results"][0]["status"] = "SKIPPED"
        self.after["results"][1]["status"] = "CREATE"

    def execute(self, **kwargs):
        options = {
            "confirm": lambda report: True,
            "confirm_phase": lambda phase: True,
        }

        options.update(kwargs)

        return engine.execute_migration_package(
            self.config, self.path, **options
        )

    def object_result(self, status="SUCCESS"):
        return ImportResult((
            ObjectImportResult(
                "Site", "site-one", status, "synthetic"
            ),
        ))

    def test_authorization_required(self):
        with patch.object(engine, "assess_migration_package") as assess:
            with self.assertRaises(engine.MigrationExecutionError):
                self.execute(confirm=None)

            assess.assert_not_called()

    def test_operator_cancel(self):
        with (
            patch.object(engine, "assess_migration_package",
                         return_value=self.report),
            patch.object(engine, "import_objects") as obj,
            patch.object(engine, "import_tasks") as tasks,
        ):
            report = self.execute(confirm=lambda report: False)

            self.assertEqual(report["status"], "CANCELLED")
            obj.assert_not_called()
            tasks.assert_not_called()

    def test_dependency_revalidation(self):
        with (
            patch.object(engine, "assess_migration_package",
                         side_effect=[self.report, self.report, self.after]),
            patch.object(engine, "import_objects",
                         return_value=self.object_result()),
            patch.object(engine, "import_tasks",
                         return_value=(
                             SchedulerResult("task-one", "SUCCESS", "verified"),
                         )) as tasks,
        ):
            report = self.execute()

            self.assertEqual(report["status"], "PARTIAL")
            self.assertEqual(report["application_version"], "1.0.0")
            self.assertEqual(report["counts"]["SUCCESS"], 2)
            self.assertEqual(report["counts"]["BLOCKED"], 1)
            self.assertEqual(tasks.call_args.kwargs["indices"], [0])
            self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_failed_object_stops_scheduler(self):
        with (
            patch.object(engine, "assess_migration_package",
                         return_value=self.report),
            patch.object(engine, "import_objects",
                         return_value=self.object_result("FAILED")),
            patch.object(engine, "import_tasks") as tasks,
        ):
            report = self.execute()

            self.assertEqual(report["status"], "STOPPED")
            tasks.assert_not_called()

    def test_changed_destination_root(self):
        changed = deepcopy(self.report)
        changed["destination_roots"]["Organization"]["id"] = "changed"

        with (
            patch.object(engine, "assess_migration_package",
                         side_effect=[self.report, changed]),
            patch.object(engine, "import_objects") as obj,
        ):
            report = self.execute()

            self.assertEqual(report["status"], "STOPPED")
            obj.assert_not_called()

    def test_uncertain_dispatch(self):
        with (
            patch.object(engine, "assess_migration_package",
                         return_value=self.report),
            patch.object(engine, "import_objects",
                         side_effect=ClientError(
                             "indeterminate_write_outcome",
                             indeterminate=True,
                         )),
            patch.object(engine, "import_tasks") as tasks,
        ):
            report = self.execute()

            self.assertEqual(report["status"], "STOPPED")
            self.assertEqual(report["counts"]["UNCONFIRMED"], 1)
            tasks.assert_not_called()

    def test_phase_declined(self):
        with (
            patch.object(engine, "assess_migration_package",
                         return_value=self.report),
            patch.object(engine, "import_objects") as obj,
        ):
            report = self.execute(confirm_phase=lambda phase: False)

            self.assertEqual(report["status"], "STOPPED")
            obj.assert_not_called()

    def test_approval_scope_cannot_expand(self):
        row = deepcopy(self.report["results"][0])
        row["status"] = "SKIPPED"

        fresh = deepcopy(row)
        fresh["status"] = "CREATE"

        approved, excluded = engine.plan_component(
            "organization", [row], [fresh]
        )

        self.assertEqual(approved, [])
        self.assertEqual(excluded[0]["status"], "BLOCKED")

    def test_unsupported_task_not_auto_approved(self):
        row = deepcopy(self.report["results"][2])
        fresh = deepcopy(row)
        fresh["status"] = "CREATE"

        approved, excluded = engine.plan_component(
            "scheduler", [row], [fresh]
        )

        self.assertEqual(approved, [])
        self.assertEqual(excluded[0]["status"], "BLOCKED")

    def test_default_scheduler_selection(self):
        normal = deepcopy(self.after["results"][1])
        uncertain = deepcopy(self.after["results"][2])

        uncertain["status"] = "CREATE"
        uncertain["reason"] = engine.UNQUALIFIED_CARDINALITY

        approved, excluded = engine.select_scheduler_rows(
            [normal, uncertain]
        )

        self.assertEqual(approved, [normal])
        self.assertEqual(excluded[0]["status"], "EXCLUDED")
        self.assertEqual(
            excluded[0]["reason"],
            "unqualified_cardinality_excluded",
        )

    def test_explicit_scheduler_selection(self):
        normal = deepcopy(self.after["results"][1])
        uncertain = deepcopy(self.after["results"][2])

        uncertain["status"] = "CREATE"
        uncertain["reason"] = engine.UNQUALIFIED_CARDINALITY

        approved, excluded = engine.select_scheduler_rows(
            [normal, uncertain],
            [uncertain["identity"]],
        )

        self.assertEqual(approved, [uncertain])
        self.assertEqual(excluded[0]["reason"], "operator_excluded")

    def test_selection_cannot_expand_scheduler_scope(self):
        row = deepcopy(self.after["results"][1])

        with self.assertRaises(engine.MigrationExecutionError):
            engine.select_scheduler_rows(
                [row], ["unexpected-identity"]
            )

    def test_default_selection_is_enforced_by_execution(self):
        initial = deepcopy(self.report)
        fresh = deepcopy(self.after)

        initial["results"][2]["status"] = "CREATE"
        fresh["results"][2]["status"] = "CREATE"
        fresh["results"][2]["reason"] = (
            engine.UNQUALIFIED_CARDINALITY
        )

        with (
            patch.object(
                engine, "assess_migration_package",
                side_effect=[initial, initial, fresh],
            ),
            patch.object(
                engine, "import_objects",
                return_value=self.object_result(),
            ),
            patch.object(
                engine, "import_tasks",
                return_value=(
                    SchedulerResult("task-one", "SUCCESS", "verified"),
                ),
            ) as tasks,
        ):
            report = self.execute()

            self.assertEqual(report["status"], "PARTIAL")
            self.assertEqual(report["counts"]["EXCLUDED"], 1)
            self.assertEqual(tasks.call_args.kwargs["indices"], [0])
            self.assertEqual(
                tasks.call_args.kwargs["cardinality_overrides"],
                set(),
            )

    def test_native_scheduler_failure_reason_preserved(self):
        row = self.after["results"][1]

        reason = (
            "post_rejection_inventory_unchanged_policy_unqualified;"
            "api=http_error;http=409;indeterminate=false"
        )

        result = engine.normalize_results(
            "scheduler",
            (SchedulerResult(row["name"], "FAILED", reason),),
            engine.row_index([row]),
        )

        self.assertEqual(result[0]["status"], "FAILED")
        self.assertEqual(result[0]["reason"], reason)

    def test_native_unknown_failure_text_not_exposed(self):
        row = self.after["results"][1]

        result = engine.normalize_results(
            "scheduler",
            (
                SchedulerResult(
                    row["name"],
                    "FAILED",
                    "synthetic-sensitive-response",
                ),
            ),
            engine.row_index([row]),
        )

        self.assertEqual(
            result[0]["reason"],
            "component_result_failed",
        )

    def test_missing_result_unconfirmed(self):
        row = self.report["results"][0]

        result = engine.normalize_results(
            "organization", (), engine.row_index([row])
        )

        self.assertEqual(result[0]["status"], "UNCONFIRMED")

    def test_native_plan_cannot_expand(self):
        self.assertFalse(engine.verify_component_plan(
            (SchedulerResult("unexpected", "CREATE", "missing"),),
            {"task-one"},
            "name",
        ))

    def test_cross_tree_collision(self):
        device = {
            "id": "source-device",
            "name": "Synthetic Device",
            "managementIp": "192.0.2.20",
            "type": "DefensePro",
        }

        row = assessment.AssessmentRow(
            "organization", "Device", "source-device",
            "Synthetic Device", "CREATE", "missing",
        )

        checked, candidates = assessment.guard_cross_tree(
            [row],
            {"organization": ({}, [], [device])},
            {"Physical": ({}, [], [
                {**device, "id": "destination-device"}
            ])},
        )

        self.assertEqual(checked[0].status, "CONFLICT")
        self.assertEqual(candidates, [])

    def test_actual_importer_creation_guard(self):
        path = self.root / "objects.json"
        save_json(path, self.tree)

        with (
            patch.object(objects, "ApiClient") as factory,
            patch.object(objects, "_destination_rows",
                         return_value=(
                             {"id": "target-root", "name": "Destination"},
                             [], [],
                         )),
        ):
            client = factory.return_value

            result = objects.import_objects(
                self.config, path, "Organization",
                confirm_destination=lambda summary: True,
                approve_create=lambda kind, identity: False,
            )

            self.assertEqual(result.status, "FAILED")
            self.assertEqual(
                result.objects[0].reason,
                "creation_not_authorized",
            )
            client.post.assert_not_called()

    def test_actual_importer_stops_uncertain_write(self):
        data = deepcopy(self.tree)

        data["sites"].append({
            "id": "site-two",
            "name": "Second Site",
            "parentOrmID": "source-root",
            "parent_site_name": "Source",
        })

        path = self.root / "objects.json"
        save_json(path, data)

        with (
            patch.object(objects, "ApiClient") as factory,
            patch.object(objects, "_destination_rows",
                         return_value=(
                             {"id": "target-root", "name": "Destination"},
                             [], [],
                         )),
        ):
            client = factory.return_value

            client.post.side_effect = ClientError(
                "indeterminate_write_outcome",
                indeterminate=True,
            )

            result = objects.import_objects(
                self.config, path, "Organization",
                confirm_destination=lambda summary: True,
                approve_create=lambda kind, identity: True,
            )

            self.assertEqual(result.status, "FAILED")
            self.assertEqual(
                result.error_code,
                "unconfirmed_object_write",
            )
            self.assertEqual(len(result.objects), 2)
            self.assertTrue(
                result.objects[0].reason.startswith(
                    "destination_outcome_uncertain:"
                )
            )
            self.assertEqual(
                result.objects[1].reason,
                "not_processed:unconfirmed_object_write",
            )
            client.post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
