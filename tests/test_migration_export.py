import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cc_vision_import import migration_export as engine
from cc_vision_import.client import ClientError
from cc_vision_import.files import save_json
from cc_vision_import.migration_package import load_package


class MigrationExportTests(unittest.TestCase):

    def setUp(self):
        self.config = SimpleNamespace(
            product="vision",
            username="synthetic-operator",
            password="synthetic-login-secret",
        )

        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)
        self.output = self.root / "migration.json"

        self.objects = {
            "sites": [],
            "devices": [{
                "name": "synthetic-device",
                "password": "synthetic-device-secret",
            }],
        }

        self.ldap = [
            {"name": "synthetic-permission"},
        ]

        self.scheduler = {
            "format": "ccv-core-scheduler",
            "schema_version": "1.0",
            "tasks": [{"name": "synthetic-task"}],
            "references": {"devices": []},
        }

        def fake_objects(config, outputs, **options):
            for path in outputs.values():
                save_json(path, self.objects)

            return {
                tree: SimpleNamespace(
                    status="SUCCESS",
                    cleanup_failed=False,
                )
                for tree in outputs
            }

        def fake_ldap(config, path, **options):
            save_json(path, self.ldap)
            return len(self.ldap)

        def fake_scheduler(config, path, **options):
            save_json(path, self.scheduler)
            return len(self.scheduler["tasks"])

        for name, implementation in (
            ("export_objects", fake_objects),
            ("export_permissions", fake_ldap),
            ("export_tasks", fake_scheduler),
        ):
            patcher = patch.object(
                engine,
                name,
                side_effect=implementation,
            )

            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)

    def export(self, **kwargs):
        return engine.export_migration_package(
            self.config,
            self.output,
            **kwargs,
        )

    def test_complete_export(self):
        summary = self.export(
            source_version="synthetic-version"
        )

        self.assertEqual(
            summary["components"],
            ["physical", "organization", "ldap", "scheduler"],
        )

        package = load_package(self.output)

        self.assertEqual(package["application_version"], "1.0.0")
        self.assertEqual(package["schema_version"], "1.0")

        self.assertEqual(
            package["components"]["organization"]["data"],
            self.objects,
        )

        self.assertEqual(
            package["components"]["ldap"]["data"],
            self.ldap,
        )

        self.assertEqual(
            package["components"]["scheduler"]["data"],
            self.scheduler,
        )

        self.export_objects.assert_called_once()
        self.export_permissions.assert_called_once()
        self.export_tasks.assert_called_once()

        self.assertEqual(
            set(self.export_objects.call_args.args[1]),
            {"Physical", "Organization"},
        )

        self.assertEqual(
            list(self.root.iterdir()),
            [self.output],
        )

    def test_selective_export(self):
        summary = self.export(
            components=("organization", "ldap")
        )

        self.assertEqual(
            summary["components"],
            ["organization", "ldap"],
        )

        self.assertEqual(
            set(self.export_objects.call_args.args[1]),
            {"Organization"},
        )

        self.export_tasks.assert_not_called()

    def test_scheduler_only(self):
        self.export(
            components=("scheduler",),
            source_version="synthetic-version",
        )

        self.export_objects.assert_not_called()
        self.export_permissions.assert_not_called()

        options = self.export_tasks.call_args.kwargs

        self.assertIs(options["enhanced"], True)
        self.assertEqual(
            options["source_version"],
            "synthetic-version",
        )

    def test_cyber_controller_source(self):
        self.config.product = "cyber-controller"

        summary = self.export(
            components=("ldap",)
        )

        self.assertEqual(
            summary["source_product"],
            "cyber-controller",
        )

    def test_connection_options_forwarded(self):
        factory = object()

        self.export(
            tls_exception_authorized=True,
            connection_factory=factory,
            allow_live=True,
        )

        for exporter in (
            self.export_objects,
            self.export_permissions,
            self.export_tasks,
        ):
            self.assertIs(
                exporter.call_args.args[0],
                self.config,
            )

            options = exporter.call_args.kwargs

            self.assertIs(
                options["tls_exception_authorized"], True
            )

            self.assertIs(
                options["connection_factory"], factory
            )

            self.assertIs(options["allow_live"], True)

    def test_invalid_selection_prevents_exports(self):
        for selection in (
            (),
            ("unknown",),
            ("ldap", "ldap"),
            "ldap",
        ):
            with self.subTest(selection=selection):
                with self.assertRaises(
                    engine.MigrationExportError
                ):
                    self.export(components=selection)

        self.export_objects.assert_not_called()
        self.export_permissions.assert_not_called()
        self.export_tasks.assert_not_called()

    def test_existing_output_prevents_exports(self):
        self.output.write_bytes(b"existing-package")

        with self.assertRaises(engine.MigrationExportError):
            self.export()

        self.assertEqual(
            self.output.read_bytes(),
            b"existing-package",
        )

        self.export_objects.assert_not_called()

    def test_failed_component_prevents_publication(self):
        self.export_permissions.side_effect = ClientError(
            "synthetic-sensitive-error"
        )

        with self.assertRaises(
            engine.MigrationExportError
        ) as caught:
            self.export()

        self.assertIn("ldap", str(caught.exception))

        self.assertNotIn(
            "synthetic-sensitive-error",
            str(caught.exception),
        )

        self.export_tasks.assert_not_called()
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_object_tls_failure_diagnostic(self):
        self.export_objects.side_effect = lambda config, outputs, **kw: {
            tree: SimpleNamespace(
                status="FAILED",
                cleanup_failed=False,
                error_code="tls_certificate_failure",
                failed_step="authentication",
            )
            for tree in outputs
        }

        with self.assertRaises(engine.MigrationExportError) as caught:
            self.export(components=("organization",))

        self.assertEqual(
            caught.exception.diagnostic,
            "component=organization;stage=authentication;"
            "code=tls_certificate_failure",
        )

        self.assertFalse(self.output.exists())
        self.export_permissions.assert_not_called()
        self.export_tasks.assert_not_called()

    def test_ldap_api_failure_diagnostic(self):
        self.export_permissions.side_effect = ClientError(
            "http_error", status=403
        )

        with self.assertRaises(engine.MigrationExportError) as caught:
            self.export(components=("ldap",))

        self.assertEqual(
            caught.exception.diagnostic,
            "component=ldap;api=http_error;http=403;"
            "indeterminate=false",
        )

        self.assertFalse(self.output.exists())

    def test_unknown_object_diagnostics_are_not_exposed(self):
        self.export_objects.side_effect = lambda config, outputs, **kw: {
            tree: SimpleNamespace(
                status="FAILED",
                cleanup_failed=False,
                error_code="synthetic-sensitive-code",
                failed_step="synthetic-sensitive-stage",
            )
            for tree in outputs
        }

        with self.assertRaises(engine.MigrationExportError) as caught:
            self.export(components=("organization",))

        self.assertNotIn(
            "synthetic-sensitive",
            caught.exception.diagnostic,
        )

    def test_missing_component_prevents_publication(self):
        self.export_objects.side_effect = lambda *a, **k: None

        with self.assertRaises(engine.MigrationExportError):
            self.export()

        self.export_permissions.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_cancelled_scheduler_prevents_publication(self):
        self.export_tasks.side_effect = lambda *a, **k: None

        with self.assertRaises(engine.MigrationExportError):
            self.export()

        self.assertEqual(list(self.root.iterdir()), [])

    def test_invalid_component_prevents_publication(self):
        def invalid_ldap(config, path, **options):
            save_json(path, {"invalid": "structure"})

        self.export_permissions.side_effect = invalid_ldap

        with self.assertRaises(engine.MigrationExportError):
            self.export()

        self.assertEqual(list(self.root.iterdir()), [])

    def test_oversized_package_prevents_publication(self):
        with self.assertRaises(engine.MigrationExportError):
            self.export(max_bytes=16)

        self.assertEqual(list(self.root.iterdir()), [])

    def test_summary_does_not_expose_credentials(self):
        summary = self.export()

        self.assertNotIn(
            "synthetic-login-secret", str(summary)
        )

        self.assertNotIn(
            "synthetic-device-secret", str(summary)
        )

        package = load_package(self.output)

        self.assertNotIn(
            "synthetic-login-secret", str(package)
        )

        self.assertIn(
            "synthetic-device-secret",
            str(package["components"]["organization"]),
        )

    def test_interruption_cleans_temporary_files(self):
        self.export_permissions.side_effect = KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.export()

        self.assertEqual(list(self.root.iterdir()), [])


    def test_failed_object_result_prevents_publication(self):
        def failed_objects(config, outputs, **options):
            for path in outputs.values():
                save_json(path, self.objects)

            return {
                tree: SimpleNamespace(
                    status="FAILED",
                    cleanup_failed=False,
                )
                for tree in outputs
            }

        self.export_objects.side_effect = failed_objects

        with self.assertRaises(engine.MigrationExportError):
            self.export()

        self.export_permissions.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
