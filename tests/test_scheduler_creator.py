import unittest
import tempfile
import json

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock

from cc_vision_import import scheduler as engine
from cc_vision_import.scheduler_schema import (
    equivalent, difference_fields, build_payload,
)
from cc_vision_import.scheduler_compatibility import assess_task
from cc_vision_import.scheduler_cli import export_menu


class SchedulerCreatorTests(unittest.TestCase):

    def setUp(self):
        self.source = {
            "name": "synthetic-task",
            "taskType": "FutureSchedulerTask",
            "taskClass": "synthetic.scheduler.Task",
            "taskCreatorUserName": "source-operator",
            "isScheduled": True,
            "devicesList": [],
            "groupNames": [],
            "time": {
                "runAlways": True,
                "minute": "30",
            },
            "additionalParams": {
                "confPassPhrase": "synthetic-value",
            },
        }

        self.destination = deepcopy(self.source)
        self.destination["taskCreatorUserName"] = (
            "destination-operator"
        )

        self.config = SimpleNamespace(
            username="destination-operator"
        )

    def test_creator_difference_remains_strict_by_default(self):
        self.assertFalse(
            equivalent(self.source, self.destination)
        )

    def test_authorized_destination_creator(self):
        self.assertTrue(equivalent(
            self.source,
            self.destination,
            destination_creator=self.config.username,
        ))

    def test_unexpected_creator_not_accepted(self):
        target = deepcopy(self.destination)
        target["taskCreatorUserName"] = "unexpected-operator"

        self.assertFalse(equivalent(
            self.source,
            target,
            destination_creator=self.config.username,
        ))

    def test_missing_creator_not_accepted(self):
        target = deepcopy(self.destination)
        target.pop("taskCreatorUserName")

        self.assertFalse(equivalent(
            self.source,
            target,
            destination_creator=self.config.username,
        ))

    def test_missing_source_creator_not_normalized(self):
        source = deepcopy(self.source)
        source.pop("taskCreatorUserName")

        self.assertFalse(equivalent(
            source,
            self.destination,
            destination_creator=self.config.username,
        ))

    def test_schedule_difference_not_ignored(self):
        target = deepcopy(self.destination)
        target["time"]["minute"] = "45"

        self.assertEqual(
            difference_fields(
                self.source,
                target,
                destination_creator=self.config.username,
            ),
            ("time",),
        )

    def test_activation_difference_not_ignored(self):
        target = deepcopy(self.destination)
        target["isScheduled"] = False

        self.assertFalse(equivalent(
            self.source,
            target,
            destination_creator=self.config.username,
        ))

    def test_credentials_difference_not_ignored(self):
        target = deepcopy(self.destination)
        target["additionalParams"]["confPassPhrase"] = (
            "different-synthetic-value"
        )

        self.assertFalse(equivalent(
            self.source,
            target,
            destination_creator=self.config.username,
        ))

    def test_original_payload_is_preserved(self):
        original = deepcopy(self.source)

        equivalent(
            self.source,
            self.destination,
            destination_creator=self.config.username,
        )

        self.assertEqual(self.source, original)

        self.assertEqual(
            build_payload(self.source)["taskCreatorUserName"],
            "source-operator",
        )

    def test_existing_task_requires_creator_authorization(self):
        existing = {
            self.source["name"].casefold(): self.destination
        }

        strict = assess_task(
            self.source, existing, {}
        )

        self.assertEqual(strict.status, "CONFLICT")

        accepted = assess_task(
            self.source, existing, {},
            destination_creator=self.config.username,
        )

        self.assertEqual(accepted.status, "SKIPPED")
        self.assertEqual(
            accepted.reason,
            "already_exists_destination_creator",
        )

    def test_creation_verified_with_authorized_creator(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.source]))

            with patch.object(engine, "ApiClient") as factory:
                client = factory.return_value.__enter__.return_value

                client.get.side_effect = [
                    [],
                    [],
                    [self.destination],
                ]

                results = engine.import_tasks(
                    self.config,
                    path,
                    assessment_only=False,
                    accept_creator_reassignment=True,
                    confirm=lambda plan: True,
                )

                self.assertEqual(results[0].status, "SUCCESS")
                self.assertEqual(
                    results[0].reason,
                    "verified_destination_creator",
                )

                client.post.assert_called_once()

    def test_readback_difference_reports_field_only(self):
        target = deepcopy(self.destination)
        target["time"]["minute"] = "45"

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.source]))

            with patch.object(engine, "ApiClient") as factory:
                client = factory.return_value.__enter__.return_value

                client.get.side_effect = [[], [], [target]]

                results = engine.import_tasks(
                    self.config,
                    path,
                    assessment_only=False,
                    accept_creator_reassignment=True,
                    confirm=lambda plan: True,
                )

                self.assertEqual(results[0].status, "FAILED")
                self.assertEqual(
                    results[0].reason,
                    "readback_configuration_difference:time",
                )

    def test_export_always_enhanced(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            reader = Mock(side_effect=["", "scheduler.json"])

            with patch(
                "cc_vision_import.scheduler_cli.export_tasks",
                return_value=1,
            ) as exporter:

                export_menu(
                    reader, Mock(), Mock(), None, False,
                    config_fn=Mock(
                        return_value=(self.config, False)
                    ),
                    path_fn=Mock(return_value=path),
                    confirm_fn=Mock(return_value=True),
                    review_fn=Mock(),
                )

            self.assertTrue(
                exporter.call_args.kwargs["enhanced"]
            )


if __name__ == "__main__":
    unittest.main()
