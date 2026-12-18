"""Regression for the current namespace renderer and shared OS collector."""

from contextlib import redirect_stderr
from copy import deepcopy
import io, json, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from config import render
from cis_lab.probes import platform as collector

GOOD = {
    "service": {
        "data": {
            "active": True,
            "pid": 1234,
            "exe": "/opt/temurin8/bin/java",
            "uid": 998,
            "gid": 998,
            "is_cassandra": True,
        }
    }
}


class CollectorTests(unittest.TestCase):
    def test_version_parsers(self):
        with patch.object(
            collector,
            "command",
            return_value='openjdk version "1.8.0_472"\nOpenJDK Runtime Environment (Temurin)(build 1.8.0_472-b08)',
        ):
            self.assertEqual(
                collector.java_facts("/opt/temurin8/bin/java")["vendor"], "Temurin"
            )
        with patch.object(collector, "command", return_value="Python 3.10.12\n"):
            self.assertEqual(
                collector.python_facts("/usr/bin/python3")["version"], "3.10.12"
            )
        with patch.object(
            collector, "command", return_value="ReleaseVersion: 4.0.19\n"
        ):
            self.assertEqual(
                collector.cassandra_facts("/opt/cassandra/bin/nodetool")["version"],
                "4.0.19",
            )

    def test_unparseable_output_is_error(self):
        with patch.object(
            collector, "command", return_value="unexpected secret=must-not-leak"
        ):
            for fn in (
                lambda: collector.java_facts("java"),
                lambda: collector.python_facts("python"),
                lambda: collector.cassandra_facts("nodetool"),
                collector.clock_facts,
            ):
                result = collector.probe(fn)
                self.assertFalse(result["ok"])
                self.assertNotIn("must-not-leak", json.dumps(result))

    def test_process_timeout_nonzero_and_permission_errors(self):
        for exc in [
            PermissionError("secret=must-not-leak"),
            FileNotFoundError(),
            subprocess.TimeoutExpired(["java"], 15, stderr="secret=must-not-leak"),
        ]:
            with patch.object(collector, "command", side_effect=exc):
                result = collector.probe(lambda: collector.java_facts("java"))
                self.assertFalse(result["ok"])
                self.assertNotIn("must-not-leak", json.dumps(result))
        with patch.object(
            collector.subprocess,
            "run",
            return_value=subprocess.CompletedProcess([], 1, "", "secret=private"),
        ):
            self.assertFalse(collector.probe(lambda: collector.command(["java"]))["ok"])

    def test_chrony_signed_offset_and_unsync(self):
        output = "Stratum : 3\nSystem time : 0.0025 seconds slow of NTP time\nLeap status : Normal\n"
        with patch.object(collector, "command", return_value=output):
            self.assertEqual(collector.clock_facts()["offset_ms"], 2.5)
            self.assertTrue(collector.clock_facts()["synchronized"])
        with patch.object(
            collector,
            "command",
            return_value=output.replace("Normal", "Not synchronised"),
        ):
            self.assertFalse(collector.clock_facts()["synchronized"])

    def test_missing_chrony_requires_offset_review(self):
        with patch.object(
            collector, "command", side_effect=[FileNotFoundError(), "yes\n"]
        ):
            self.assertIsNone(collector.clock_facts()["offset_ms"])

    def test_unknown_account_is_observed_absence(self):
        with patch.object(collector.pwd, "getpwnam", side_effect=KeyError):
            self.assertEqual(
                collector.account_facts("missing", "missing"), {"exists": False}
            )

    def test_runtime_java_is_selected(self):
        runtime = deepcopy(GOOD["service"]["data"])
        with (
            patch.object(collector, "service_facts", return_value=runtime),
            patch.object(collector, "java_facts", return_value={}) as java,
            patch.object(collector, "os_facts", return_value={}),
            patch.object(collector, "account_facts", return_value={}),
            patch.object(collector, "python_facts", return_value={}),
            patch.object(collector, "cassandra_facts", return_value={}),
            patch.object(collector, "clock_facts", return_value={}),
        ):
            collector.collect({})
            java.assert_called_once_with(runtime["exe"])

    def test_service_reads_actual_proc_identity(self):
        props = "LoadState=loaded\nActiveState=active\nUser=cassandra\nGroup=cassandra\nMainPID=1234\n"
        with (
            patch.object(collector, "command", return_value=props),
            patch.object(
                Path,
                "read_text",
                return_value="Uid:\t0\t998\t998\t998\nGid:\t0\t998\t998\t998\n",
            ),
            patch.object(
                Path,
                "read_bytes",
                return_value=b"java\0org.apache.cassandra.service.CassandraDaemon\0",
            ),
            patch.object(
                collector.os, "readlink", return_value="/opt/temurin8/bin/java"
            ),
        ):
            facts = collector.service_facts("cassandra.service")
            self.assertEqual(facts["uid"], 998)
            self.assertTrue(facts["is_cassandra"])

    def test_malformed_systemd_output_is_error_absent_unit_is_observed(self):
        with patch.object(collector, "command", return_value="unexpected"):
            self.assertFalse(
                collector.probe(lambda: collector.service_facts("cassandra.service"))[
                    "ok"
                ]
            )
        with patch.object(collector, "command", return_value="LoadState=not-found\n"):
            self.assertFalse(collector.service_facts("cassandra.service")["active"])


class RendererTests(unittest.TestCase):
    def test_merge_preserves_unowned_and_does_not_alias_inputs(self):
        base = {"authenticator": "PasswordAuthenticator", "custom_option": True}
        updates = {"data_file_directories": ["/var/lib/cassandra/data"]}
        merged = render.merge_cassandra_yaml(base, updates, "TV1")
        merged["data_file_directories"].append("/other")
        self.assertEqual(updates["data_file_directories"], ["/var/lib/cassandra/data"])
        self.assertEqual(merged["authenticator"], base["authenticator"])
        self.assertTrue(merged["custom_option"])

    def test_cross_namespace_unknown_key_and_owner_rejected(self):
        for owner, values in [
            ("TV1", {"authenticator": "AllowAllAuthenticator"}),
            ("TV2", {"audit_logging_options": {}}),
            ("TV4", {"authenticator": "x"}),
            ("TV1", {"unknown": True}),
            ("BAD", {"cluster_name": "x"}),
        ]:
            with (
                self.subTest(owner=owner, values=values),
                self.assertRaises(PermissionError),
            ):
                render.merge_cassandra_yaml({}, values, owner)

    def test_null_and_conflicting_interface_rejected(self):
        for base, updates in [
            ({}, {"cluster_name": None}),
            ({"listen_address": "localhost"}, {"listen_interface": "eth0"}),
        ]:
            with self.assertRaises(ValueError):
                render.merge_cassandra_yaml(base, updates, "TV1" if not base else "TV3")

    def test_duplicate_and_unsafe_yaml_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "test.yml"
            for source in (
                "TV1: {}\nTV1: {}",
                '!!python/object/apply:os.system ["false"]',
                "TV1: {cluster_name: a, cluster_name: b}",
            ):
                file.write_text(source)
                with self.assertRaises((ValueError, render.yaml.YAMLError)):
                    render.load_mapping(file)

    def test_offline_cli_atomic_and_same_path_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            base, updates, out = [
                Path(directory) / name
                for name in ("base.yml", "updates.yml", "candidate.yml")
            ]
            base.write_text(
                "cluster_name: original\nauthenticator: PasswordAuthenticator\n"
            )
            updates.write_text("TV1: {cluster_name: CISLab}\n")
            self.assertEqual(
                render.main(
                    ["--base", str(base), "--updates", str(updates), "--out", str(out)]
                ),
                0,
            )
            self.assertEqual(render.load_mapping(out)["cluster_name"], "CISLab")
            self.assertIn("original", base.read_text())
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            updates.write_text("TV1: {authenticator: WRONG}\n")
            before = out.read_bytes()
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                render.main(
                    ["--base", str(base), "--updates", str(updates), "--out", str(out)]
                )
            self.assertEqual(out.read_bytes(), before)
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                render.main(
                    ["--base", str(base), "--updates", str(updates), "--out", str(base)]
                )
