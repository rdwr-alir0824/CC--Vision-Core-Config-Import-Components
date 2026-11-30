import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from cc_vision_import import scheduler as engine
from cc_vision_import.scheduler_schema import (
    build_payload, enhanced_backup, read_backup,
    equivalent, RUNTIME_FIELDS,
)
from cc_vision_import.scheduler_references import index_devices
from cc_vision_import.scheduler_compatibility import assess_task


class SchedulerGenericTests(unittest.TestCase):

    def setUp(self):
        self.task = {
            "name": "synthetic-task",
            "taskType": "FutureSchedulerTask",
            "taskClass": "synthetic.future.Task",
            "isScheduled": True,
            "devicesList": ["device-one"],
            "groupNames": [],
            "time": {
                "runAlways": True,
                "minute": "30",
            },
            "ormID": "source-task-id",
            "jobstatus": {},
            "taskStatus": {},
            "previousFeedMd5": "",
        }

        self.device = {
            "name": "device-one",
            "managementIp": "192.0.2.10",
            "type": "DefensePro",
            "id": "source-device-id",
        }

        self.destination = deepcopy(self.device)
        self.destination["id"] = "destination-device-id"

    def test_native_and_enhanced_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"

            path.write_text(json.dumps([self.task]))

            tasks, devices = read_backup(path)
            self.assertEqual(tasks, [self.task])
            self.assertIsNone(devices)

            backup = enhanced_backup(
                [self.task], [self.device],
                "cyber-controller", "synthetic-version",
            )

            path.write_text(json.dumps(backup))

            tasks, devices = read_backup(path)
            self.assertEqual(tasks, [self.task])
            self.assertEqual(devices, [self.device])

    def test_unknown_task_type_not_automatically_rejected(self):
        result = assess_task(
            self.task, {},
            index_devices([self.destination]),
            index_devices([self.device]),
        )

        self.assertEqual(result.status, "CREATE")

    def test_runtime_fields_removed_without_mutating_source(self):
        original = deepcopy(self.task)
        payload = build_payload(self.task)

        self.assertEqual(self.task, original)

        for field in RUNTIME_FIELDS:
            self.assertNotIn(field, payload)

        self.assertEqual(payload["time"]["minute"], "30")
        self.assertTrue(payload["isScheduled"])

    def test_runtime_state_ignored(self):
        destination = deepcopy(self.task)
        destination["ormID"] = "different-id"
        destination["jobstatus"] = {"status": "changed"}

        self.assertTrue(equivalent(self.task, destination))

    def test_schedule_change_is_significant(self):
        destination = deepcopy(self.task)
        destination["time"]["minute"] = 30

        self.assertFalse(equivalent(self.task, destination))

    def test_missing_device(self):
        result = assess_task(
            self.task, {}, {},
            index_devices([self.device]),
        )

        self.assertEqual(result.status, "UNRESOLVED")

    def test_different_device_identity(self):
        destination = deepcopy(self.destination)
        destination["managementIp"] = "192.0.2.20"

        result = assess_task(
            self.task, {},
            index_devices([destination]),
            index_devices([self.device]),
        )

        self.assertEqual(result.status, "CONFLICT")

    def test_unqualified_policy_association(self):
        task = deepcopy(self.task)
        task["networkPolicies"] = [{
            "deviceId": "source-device-id"
        }]

        result = assess_task(
            task, {},
            index_devices([self.destination]),
            index_devices([self.device]),
        )

        self.assertEqual(result.status, "UNSUPPORTED")

    def test_unknown_configuration_not_silently_removed(self):
        task = deepcopy(self.task)
        task["futureField"] = {"configuration": "value"}

        self.assertIn("futureField", build_payload(task))

        result = assess_task(
            task, {},
            index_devices([self.destination]),
        )

        self.assertEqual(result.status, "UNSUPPORTED")

    def test_assessment_does_not_authorize_post(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task]))

            with (
                patch.object(engine, "ApiClient") as factory,
                patch.object(
                    engine, "collect_devices",
                    return_value=[self.destination],
                ),
            ):
                client = factory.return_value.__enter__.return_value
                client.get.return_value = []

                results = engine.import_tasks(
                    None, path, assessment_only=True,
                )

                self.assertEqual(results[0].status, "CREATE")
                client.post.assert_not_called()

                operations = factory.call_args.kwargs["operations"]

                self.assertTrue(all(
                    method == engine.HttpMethod.GET
                    for method, _ in operations
                ))

    def test_import_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task]))

            with (
                patch.object(engine, "ApiClient") as factory,
                patch.object(
                    engine, "collect_devices",
                    return_value=[self.destination],
                ),
            ):
                client = factory.return_value.__enter__.return_value
                client.get.return_value = []

                results = engine.import_tasks(
                    None, path,
                    assessment_only=False,
                    confirm=lambda plan: False,
                )

                self.assertEqual(results[0].status, "CANCELLED")
                client.post.assert_not_called()

    def test_create_and_verify(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task]))

            with (
                patch.object(engine, "ApiClient") as factory,
                patch.object(
                    engine, "collect_devices",
                    return_value=[self.destination],
                ),
            ):
                client = factory.return_value.__enter__.return_value

                client.get.side_effect = [
                    [],
                    [],
                    [self.task],
                ]

                results = engine.import_tasks(
                    None, path,
                    assessment_only=False,
                    confirm=lambda plan: True,
                )

                self.assertEqual(results[0].status, "SUCCESS")
                client.post.assert_called_once()

    def test_uncertain_readback_stops_other_writes(self):
        second = deepcopy(self.task)
        second["name"] = "second-task"

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scheduler.json"
            path.write_text(json.dumps([self.task, second]))

            with (
                patch.object(engine, "ApiClient") as factory,
                patch.object(
                    engine, "collect_devices",
                    return_value=[self.destination],
                ),
            ):
                client = factory.return_value.__enter__.return_value
                client.get.side_effect = [[], [], []]

                results = engine.import_tasks(
                    None, path,
                    assessment_only=False,
                    confirm=lambda plan: True,
                )

                self.assertEqual(results[0].status, "FAILED")
                self.assertEqual(results[1].status, "NOT_ATTEMPTED")
                client.post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
