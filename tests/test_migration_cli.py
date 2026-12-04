import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock, patch

from cc_vision_import.ccv import main
from cc_vision_import import migration_cli as cli
from cc_vision_import.files import load_json
from cc_vision_import.migration_package import (
    create_package,
    save_package,
)


SECRET = "synthetic-cli-secret"


class MigrationCliTests(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)
        self.path = self.root / "package.json"
        self.report_path = self.root / "report.json"

        self.package = create_package(
            {
                "organization": {
                    "source_root": {
                        "id": "source-root",
                        "name": "Source",
                    },
                    "sites": [],
                    "devices": [],
                },
            },
            source_product="vision",
            application_version="0.8.3",
        )

        save_package(self.path, self.package)

        self.report = {
            "format": "ccv-core-assessment",
            "application_version": "0.8.4",
            "assessment_only": True,
            "configuration_writes": 0,
            "package_sha256": self.package["sha256"],
            "destination_origin":
                "https://destination.example.invalid",
            "destination_product": "cyber-controller",
            "destination_version": None,
            "destination_roots": {},
            "counts": {},
            "results": [],
        }

    def run_cli(self, inputs, *, argv=None):
        self.reader = Mock(
            side_effect=[*inputs, "13"]
        )

        self.password = Mock(return_value=SECRET)
        self.messages = []

        with patch.dict("os.environ", {
            "CCV_ALLOW_INSECURE_TLS_EXCEPTION": "true",
            "CCV_TRUSTED_CA": "",
        }):
            result = main(
                ["--allow-live"] if argv is None else argv,
                input_fn=self.reader,
                password_fn=self.password,
                output_fn=self.messages.append,
            )

        self.assertEqual(result, 0)

        output = "\n".join(self.messages)

        self.assertNotIn(SECRET, output)

        return output

    def destination_inputs(self, option):
        return [
            option,
            str(self.path),
            "2",
            "destination.example.invalid",
            "synthetic-operator",
            "",
            "",
            str(self.report_path),
            "y",
        ]

    def test_menu_info_available_offline(self):
        output = self.run_cli(["12"], argv=[])

        self.assertIn("Application version: 1.0.0", output)
        self.assertIn("13. Exit", output)
        self.password.assert_not_called()

    def test_info_does_not_require_live_authorization(self):
        output = self.run_cli(
            ["12"], argv=["--interactive-live"]
        )

        self.assertIn("Application version: 1.0.0", output)

        self.assertFalse(any(
            "Authorize live API access" in call.args[0]
            for call in self.reader.call_args_list
        ))

    def test_local_package_inspection(self):
        with (
            patch.object(cli, "assess_migration_package") as assess,
            patch.object(cli, "execute_migration_package") as execute,
        ):
            output = self.run_cli(
                ["11", str(self.path)], argv=[]
            )

        self.assertIn("Package integrity: VERIFIED", output)
        assess.assert_not_called()
        execute.assert_not_called()
        self.password.assert_not_called()

    def test_integrated_api_operations_blocked_offline(self):
        with (
            patch.object(cli, "export_migration_package") as export,
            patch.object(cli, "assess_migration_package") as assess,
            patch.object(cli, "execute_migration_package") as execute,
        ):
            output = self.run_cli(
                ["8", "9", "10"], argv=[]
            )

        self.assertIn("Live API dispatch disabled", output)
        export.assert_not_called()
        assess.assert_not_called()
        execute.assert_not_called()
        self.password.assert_not_called()

    def test_interactive_live_decline(self):
        with patch.object(
            cli, "execute_migration_package"
        ) as execute:
            self.run_cli(
                ["10", "n"],
                argv=["--interactive-live"],
            )

        execute.assert_not_called()
        self.password.assert_not_called()

    def test_invalid_package_rejected_before_credentials(self):
        self.path.write_text(
            "invalid-json", encoding="utf-8"
        )

        with patch.object(
            cli, "assess_migration_package"
        ) as assess:
            output = self.run_cli(
                ["9", str(self.path)]
            )

        self.assertIn("could not be completed", output)
        assess.assert_not_called()
        self.password.assert_not_called()

    def test_export_dispatches_selected_components(self):
        destination = self.root / "export.json"

        with patch.object(
            cli,
            "export_migration_package",
            return_value={
                "package_id": "synthetic-id",
            },
        ) as export:
            output = self.run_cli([
                "8",
                "1",
                "source.example.invalid",
                "synthetic-operator",
                "",
                "",
                "2,3",
                str(destination),
                "y",
            ])

        export.assert_called_once()

        self.assertEqual(
            export.call_args.kwargs["components"],
            ("organization", "ldap"),
        )

        self.assertTrue(
            export.call_args.kwargs["allow_live"]
        )

        self.assertIn(
            "Migration package export: SUCCESS",
            output,
        )

    def test_export_cancellation(self):
        with patch.object(
            cli, "export_migration_package"
        ) as export:
            self.run_cli([
                "8", "1",
                "source.example.invalid",
                "synthetic-operator",
                "", "", "a",
                str(self.root / "export.json"),
                "n",
            ])

        export.assert_not_called()

    def test_assessment_saves_json_report(self):
        with (
            patch.object(
                cli,
                "assess_migration_package",
                return_value=self.report,
            ) as assess,
            patch.object(
                cli, "execute_migration_package"
            ) as execute,
        ):
            output = self.run_cli(
                self.destination_inputs("9")
            )

        assess.assert_called_once()
        execute.assert_not_called()

        self.assertEqual(
            load_json(self.report_path),
            self.report,
        )

        self.assertIn(
            "Configuration writes requested: 0",
            output,
        )

        self.assertIn("Report saved:", output)

    def test_existing_report_prevents_dispatch(self):
        self.report_path.write_text(
            "preserve-existing",
            encoding="utf-8",
        )

        with patch.object(
            cli, "assess_migration_package"
        ) as assess:
            # No final discovery answer: validation stops earlier.
            output = self.run_cli(
                self.destination_inputs("9")[:-1]
            )

        assess.assert_not_called()

        self.assertIn("Output already exists", output)

        self.assertEqual(
            self.report_path.read_text(),
            "preserve-existing",
        )

    def test_assessment_binding_mismatch(self):
        changed = {
            **self.report,
            "package_sha256": "different-package",
        }

        with patch.object(
            cli,
            "assess_migration_package",
            return_value=changed,
        ):
            output = self.run_cli(
                self.destination_inputs("9")
            )

        self.assertIn("binding mismatch", output)
        self.assertFalse(self.report_path.exists())

    def test_execution_uses_initial_and_phase_authorization(self):
        execution = {
            **self.report,
            "format": "ccv-core-execution",
            "assessment_only": False,
            "status": "SUCCESS",
            "reason": None,
            "phases": [],
        }

        def invoke(*args, **kwargs):
            self.assertTrue(
                kwargs["confirm"](self.report)
            )

            self.assertTrue(
                kwargs["confirm_phase"]({
                    "component": "organization",
                    "destination_root": None,
                    "approved_candidates": [],
                    "excluded": [],
                    "enabled_scheduler_tasks": 0,
                    "ldap_role_policy_review_required": False,
                })
            )

            return execution

        with patch.object(
            cli,
            "execute_migration_package",
            side_effect=invoke,
        ) as execute:
            output = self.run_cli([
                *self.destination_inputs("10"),
                "y", "y",
            ])

        execute.assert_called_once()

        self.assertEqual(
            load_json(self.report_path),
            execution,
        )

        self.assertIn(
            "Migration status: SUCCESS",
            output,
        )

    def test_ldap_manual_review_decline(self):
        def invoke(*args, **kwargs):
            self.assertTrue(
                kwargs["confirm"](self.report)
            )

            self.assertFalse(
                kwargs["confirm_phase"]({
                    "component": "ldap",
                    "destination_root": None,
                    "approved_candidates": [],
                    "excluded": [],
                    "enabled_scheduler_tasks": 0,
                    "ldap_role_policy_review_required": True,
                })
            )

            return {
                **self.report,
                "format": "ccv-core-execution",
                "assessment_only": False,
                "status": "STOPPED",
                "reason": "operator_cancelled_phase",
                "phases": [],
            }

        with patch.object(
            cli,
            "execute_migration_package",
            side_effect=invoke,
        ):
            output = self.run_cli([
                *self.destination_inputs("10"),
                "y", "n",
            ])

        self.assertIn("manual destination validation", output)
        self.assertIn("Migration status: STOPPED", output)

    def test_scheduler_activation_decline(self):
        def invoke(*args, **kwargs):
            self.assertTrue(
                kwargs["confirm"](self.report)
            )

            self.assertFalse(
                kwargs["confirm_phase"]({
                    "component": "scheduler",
                    "destination_root": None,
                    "approved_candidates": [],
                    "excluded": [],
                    "enabled_scheduler_tasks": 1,
                    "ldap_role_policy_review_required": False,
                })
            )

            return {
                **self.report,
                "format": "ccv-core-execution",
                "assessment_only": False,
                "status": "STOPPED",
                "reason": "operator_cancelled_phase",
                "phases": [],
            }

        with patch.object(
            cli,
            "execute_migration_package",
            side_effect=invoke,
        ):
            output = self.run_cli([
                *self.destination_inputs("10"),
                "y", "n",
            ])

        self.assertIn("Enabled candidate tasks: 1", output)
        self.assertIn("Migration status: STOPPED", output)

    def test_integrated_scheduler_default_selection(self):
        candidates = [
            {
                "identity": "standard-task",
                "name": "Standard task",
                "reason": "candidate_requires_operator_approval",
            },
            {
                "identity": "uncertain-task",
                "name": "Uncertain task",
                "reason": cli.UNQUALIFIED_CARDINALITY,
            },
        ]

        def invoke(*args, **kwargs):
            self.assertTrue(kwargs["confirm"](self.report))

            self.assertEqual(
                kwargs["select_scheduler"](candidates),
                ("standard-task",),
            )

            return {
                **self.report,
                "format": "ccv-core-execution",
                "assessment_only": False,
                "status": "PARTIAL",
                "reason": None,
                "phases": [],
            }

        with patch.object(
            cli,
            "execute_migration_package",
            side_effect=invoke,
        ):
            output = self.run_cli([
                *self.destination_inputs("10"),
                "y", "d",
            ])

        self.assertIn("excluded by default", output)

    def test_report_publication_does_not_overwrite(self):
        self.report_path.write_text(
            "original", encoding="utf-8"
        )

        with self.assertRaises(FileExistsError):
            cli.publish_report(
                self.report_path, self.report
            )

        self.assertEqual(
            self.report_path.read_text(),
            "original",
        )


if __name__ == "__main__":
    unittest.main()
