import io
import unittest

from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from cc_vision_import.ccv import main
from cc_vision_import.scheduler_cli import choose_tasks
from cc_vision_import.scheduler_schema import SchedulerError


class SchedulerCliTests(unittest.TestCase):

    def setUp(self):
        self.tasks = [
            {
                "name": "synthetic-one",
                "taskType": "FutureTaskA",
                "isScheduled": True,
            },
            {
                "name": "synthetic-two",
                "taskType": "FutureTaskB",
                "isScheduled": False,
            },
            {
                "name": "synthetic-three",
                "taskType": "FutureTaskA",
                "isScheduled": True,
            },
        ]

    def test_select_all(self):
        self.assertEqual(
            choose_tasks(self.tasks, Mock(return_value=""), Mock()),
            [0, 1, 2],
        )

    def test_select_individual(self):
        reader = Mock(side_effect=["s", "1,3"])

        self.assertEqual(
            choose_tasks(self.tasks, reader, Mock()),
            [0, 2],
        )

    def test_select_by_type(self):
        reader = Mock(side_effect=["t", "1"])

        self.assertEqual(
            choose_tasks(self.tasks, reader, Mock()),
            [0, 2],
        )

    def test_cancel_selection(self):
        self.assertIsNone(
            choose_tasks(
                self.tasks, Mock(return_value="q"), Mock()
            )
        )

    def test_duplicate_selection_rejected(self):
        reader = Mock(side_effect=["s", "1,1"])

        with self.assertRaises(SchedulerError):
            choose_tasks(self.tasks, reader, Mock())

    def test_offline_menu_blocks_scheduler_dispatch(self):
        reader = Mock(side_effect=["6", "7", "13"])
        password = Mock()

        with (
            patch("cc_vision_import.ccv._export_scheduler") as export,
            patch("cc_vision_import.ccv._import_scheduler") as importer,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(
                main([], input_fn=reader, password_fn=password), 0
            )

        export.assert_not_called()
        importer.assert_not_called()
        password.assert_not_called()

    def test_interactive_live_dispatch_requires_authorization(self):
        reader = Mock(side_effect=["6", "y", "7", "n", "13"])

        with (
            patch("cc_vision_import.ccv._export_scheduler") as export,
            patch("cc_vision_import.ccv._import_scheduler") as importer,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(
                main(
                    ["--interactive-live"],
                    input_fn=reader,
                    password_fn=Mock(),
                ),
                0,
            )

        export.assert_called_once()
        importer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
