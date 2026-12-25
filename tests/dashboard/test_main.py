import subprocess
from types import SimpleNamespace

from dashboard import __main__ as main_mod


def _fake_git(heads):
    def run(cmd, **kw):
        if "rev-parse" in cmd:
            return SimpleNamespace(returncode=0, stdout=heads.pop(0) + "\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    return run


def test_restarts_with_new_code_when_pull_changed_head(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.delenv(main_mod.PULLED_FLAG, raising=False)
    monkeypatch.setattr(subprocess, "run", _fake_git(["aaa", "bbb"]))
    execs = []
    monkeypatch.setattr(main_mod.os, "execv", lambda exe, argv: execs.append(argv))
    main_mod._pull_and_restart_if_changed(tmp_path)
    assert execs and execs[0][1:3] == ["-m", "dashboard"]


def test_no_restart_when_nothing_new_or_already_restarted(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    execs = []
    monkeypatch.setattr(main_mod.os, "execv", lambda exe, argv: execs.append(argv))
    monkeypatch.delenv(main_mod.PULLED_FLAG, raising=False)
    monkeypatch.setattr(subprocess, "run", _fake_git(["aaa", "aaa"]))
    main_mod._pull_and_restart_if_changed(tmp_path)
    monkeypatch.setenv(main_mod.PULLED_FLAG, "1")
    main_mod._pull_and_restart_if_changed(tmp_path)  # 다시 시작한 뒤엔 pull 안 함(무한 반복 방지)
    assert execs == []


def test_watch_once_restarts_only_when_new_and_idle(tmp_path):
    restarts = []
    assert main_mod.watch_once(tmp_path, pull=lambda r: False, restart=lambda: restarts.append(1)) == "same"
    assert main_mod.watch_once(tmp_path, pull=lambda r: True, restart=lambda: restarts.append(1)) == "restarted"
    (tmp_path / "out" / "2026-12-26").mkdir(parents=True)
    (tmp_path / "out" / "2026-12-26" / ".making").write_text("1/3 대본")
    pulled = []
    assert main_mod.watch_once(tmp_path, pull=lambda r: pulled.append(1) or True,
                               restart=lambda: restarts.append(1)) == "making"
    assert restarts == [1] and pulled == []
