"""Package, release and transaction safeguards in an isolated temporary filesystem."""

from pathlib import Path
from types import SimpleNamespace
import hashlib, io, json, os
import pytest
from cis_lab import remediation_platform as platform
from cis_lab.remediation_support import RemediationInputError


def test_release_sha_mismatch_happens_before_service_changes(tmp_path, monkeypatch):
    opener = SimpleNamespace(
        open=lambda *a, **k: io.BytesIO(b"NOT THE REVIEWED RELEASE")
    )
    monkeypatch.setattr(platform.urllib.request, "build_opener", lambda *a: opener)
    tx = SimpleNamespace(folder=tmp_path)
    with pytest.raises(RemediationInputError, match="SHA256"):
        platform.fetch_artifact(
            tx, {"url": "https://example.test/release.tar.gz", "sha256": "0" * 64}
        )


def test_release_download_preserves_exact_verified_bytes(tmp_path, monkeypatch):
    payload = b"SYNTHETIC RELEASE CONTENT"
    monkeypatch.setattr(
        platform.urllib.request,
        "build_opener",
        lambda *a: SimpleNamespace(open=lambda *a, **k: io.BytesIO(payload)),
    )
    path = platform.fetch_artifact(
        SimpleNamespace(folder=tmp_path),
        {
            "url": "https://example.test/release.tar.gz",
            "sha256": hashlib.sha256(payload).hexdigest(),
        },
    )
    assert path.read_bytes() == payload and path.stat().st_mode & 0o077 == 0


def test_release_redirect_never_downgrades_https():
    with pytest.raises(RemediationInputError):
        platform.HTTPSOnly().redirect_request(
            None, None, 302, "", {}, "http://example.test/payload"
        )


def test_ntp_source_inputs_reject_command_injection():
    from controls.cis_1_6.remediation import plan

    with pytest.raises(RemediationInputError):
        plan({}, {}, {"servers": ["ntp.example.test; touch /tmp/unsafe"]})


def test_ntp_source_repair_preserves_other_chrony_options(tmp_path, monkeypatch):
    original = platform.Path
    config = tmp_path / "chrony.conf"
    config.write_text(
        "pool bad.example.test iburst\nmakestep 1 3\n# retain this comment\n"
    )
    monkeypatch.setattr(
        platform,
        "Path",
        lambda value: (
            config if str(value) == "/etc/chrony/chrony.conf" else original(value)
        ),
    )
    calls = []
    tx = SimpleNamespace(
        state={},
        persist=lambda: None,
        record=lambda *a, **k: None,
        run=lambda argv, **kw: calls.append(argv) or "",
        write=lambda path, data: original(path).write_bytes(data),
    )
    platform.time_sync(
        tx, {"service": "chrony", "servers": ["ntp.example.test", "192.0.2.10"]}
    )
    text = config.read_text()
    assert "bad.example.test" not in text and "makestep 1 3" in text
    assert "server ntp.example.test iburst" in text and "# retain this comment" in text
    assert all("cassandra" not in command for command in calls)


def test_protected_service_user_is_refused_before_any_os_commands():
    tx = SimpleNamespace(
        run=lambda *a, **k: pytest.fail("No command may target a member")
    )
    with pytest.raises(RemediationInputError):
        platform.identity(
            tx, {"user": "tv2", "group": "cassandra", "uid": 1002, "gid": 998}
        )


def test_python_package_backup_failure_prevents_install(tmp_path, monkeypatch):
    original = platform.Path

    class MappedPath:
        def __new__(cls, value):
            if str(value) == "/etc/os-release":
                return SimpleNamespace(
                    read_text=lambda: 'ID=ubuntu\nVERSION_ID="22.04"\n'
                )
            return original(value)

    monkeypatch.setattr(platform, "Path", MappedPath)
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        if argv[0] == "dpkg-query":
            return "3.10.12-old"
        if argv[:2] == ["apt-get", "download"]:
            raise RuntimeError("OLD PACKAGE NOT AVAILABLE")
        return ""

    tx = SimpleNamespace(folder=tmp_path, run=run)
    with pytest.raises(RuntimeError):
        platform.python_packages(
            tx,
            {
                "packages": {"python3.10": "3.10.12-new"},
                "version": "3.10.12",
                "executable": "/usr/bin/python3.10",
            },
        )
    assert not any(cmd[:2] == ["apt-get", "install"] for cmd in calls)


def test_python_package_executor_pins_and_verifies_revisions(tmp_path, monkeypatch):
    original = platform.Path

    class MappedPath:
        def __new__(cls, value):
            if str(value) == "/etc/os-release":
                return SimpleNamespace(
                    read_text=lambda: 'ID=ubuntu\nVERSION_ID="22.04"\n'
                )
            return original(value)

    monkeypatch.setattr(platform, "Path", MappedPath)
    packages = {"python3.10": "3.10.12-new", "libpython3.10-stdlib": "3.10.12-new"}
    state = {key: "3.10.12-old" for key in packages}
    commands = []

    def run(argv, **kwargs):
        commands.append(argv)
        if argv[0] == "dpkg-query":
            return state[argv[-1]]
        if argv[:2] == ["apt-get", "download"]:
            (kwargs["cwd"] / (argv[-1].split("=")[0] + ".deb")).write_bytes(
                b"SYNTHETIC DEB BACKUP"
            )
            return ""
        if argv[:2] == ["apt-get", "install"]:
            state.update(packages)
            return ""
        if argv[0] == "/usr/bin/python3.10":
            return "Python 3.10.12"
        return ""

    tx = SimpleNamespace(
        folder=tmp_path,
        run=run,
        state={},
        record=lambda *a, **k: None,
        persist=lambda: None,
    )
    platform.python_packages(
        tx,
        {
            "packages": packages,
            "version": "3.10.12",
            "executable": "/usr/bin/python3.10",
        },
    )
    installation = next(cmd for cmd in commands if cmd[:2] == ["apt-get", "install"])
    assert "--no-remove" in installation
    assert all(k + "=" + v in installation for k, v in packages.items())
    assert not any("update-alternatives" in cmd for cmd in commands)


def test_cassandra_upgrade_will_not_rollback_after_sstable_rewrite(tmp_path):
    from cis_lab.remediation_runtime import Transaction

    tx = object.__new__(Transaction)
    tx.state = {"sstables_upgrade_started": True}
    with pytest.raises(RemediationInputError, match="SSTable"):
        tx.rollback_files()


def test_partial_journal_status_never_returns_file_backup_or_secret(
    tmp_path, monkeypatch
):
    from contextlib import nullcontext
    from cis_lab import remediation_runtime as runtime

    identifier = "a" * 32
    folder = tmp_path / identifier
    folder.mkdir()
    (folder / "state.json").write_text(
        json.dumps(
            {
                "id": identifier,
                "phase": "RECOVERY_REQUIRED",
                "files": {"config": {"content": "SENSITIVE BACKUP"}},
                "events": [{"event": "CQL_OPERATION_PENDING", "role": "cassandra"}],
            }
        )
    )
    monkeypatch.setattr(runtime, "BASE", tmp_path)
    monkeypatch.setattr(runtime, "locked", lambda: nullcontext())
    result = runtime.dispatch(
        {"operation": "status-general", "transaction": identifier}, None
    )
    assert (
        result["phase"] == "RECOVERY_REQUIRED"
        and "files" not in result
        and "SENSITIVE" not in json.dumps(result)
    )
