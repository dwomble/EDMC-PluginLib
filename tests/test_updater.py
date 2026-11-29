"""
Unit tests for utils/updater.py's PLUGINS.md-compliant HTTP conventions
(new_session() + a User-Agent blended with EDMC's own, not a bespoke string).

Run with:
    .venv/bin/python -m pytest tests/test_updater.py -v --tb=short
"""
import os
import zipfile
from _pytest.tmpdir import tmp_path
import pytest
from typing import Generator
from semantic_version import Version # type: ignore

import tests.edmc.requests as mock_requests

from demoplugin.utils.updater import Updater, read_version_file
import demoplugin.utils.updater as updater_module

@pytest.fixture(autouse=True)
def clear_mock_calls() -> Generator[None, None, None]:
    """ Also forces mock mode -- _use_live is a global a
    prior harness test may have left True, and it never
    resets on its own. """
    previous:bool = mock_requests.live_requests()
    mock_requests.live_requests(False)
    yield
    mock_requests.live_requests(previous)

class TestUpdaterUserAgent:

    def test_get_release_sends_agent(self, tmp_path) -> None:
        updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
        mock_requests.queue_response("get", mock_requests.MockResponse(status_code=404))

        updater.get_release()

        call = mock_requests._mock_requests.calls[-1]
        assert call['headers']['User-Agent'] == "EDMC-TestHarness/1.0 EDMC-DummyPlugin-Updater"

    def test_download_sends_agent(self, tmp_path) -> None:
        updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
        updater.update_version = "1.2.3" # type: ignore
        updater.download_url = "https://example.invalid/release.zip"
        mock_requests.queue_response("get", mock_requests.MockResponse(status_code=404))

        updater.download_zip()

        call = mock_requests._mock_requests.calls[-1]
        assert call['headers']['User-Agent'] == "EDMC-TestHarness/1.0 EDMC-DummyPlugin-Updater"

def _make_updater_with_zip(tmp_path, zip_contents:dict[str, str]) -> Updater:
    """ Build a ready to install zip file. """
    updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
    updater.install_update = True
    updater.update_version = "1.2.3" # type: ignore

    (tmp_path / "updates").mkdir(exist_ok=True)
    zip_file:str = str(tmp_path / "updates" / "release.zip")
    with zipfile.ZipFile(zip_file, 'w') as zf:
        for name, content in zip_contents.items():
            zf.writestr(name, content)
    updater.zip_downloaded = zip_file
    return updater

class _SyncThread:
    """ Runs the target on start(), so a test sees its effects immediately. """
    def __init__(self, target, args=(), **kw) -> None:
        self.target, self.args = target, args

    def start(self) -> None:
        self.target(*self.args)

class TestUpdaterGitCheckout:

    def test_git_skips_update(self, tmp_path, monkeypatch) -> None:
        (tmp_path / ".git").mkdir()
        monkeypatch.setattr(updater_module, "Thread", _SyncThread)
        updater = Updater(str(tmp_path), "dwomble", "PluginLib-git-skip")
        updater.delay = 0
        monkeypatch.setattr(updater, "get_release", lambda: pytest.fail("a dev copy queried GitHub"))

        updater.check_for_update(Version("0.0.0"))

        assert not updater.update_available

    def test_git_still_runs_extra(self, tmp_path, monkeypatch) -> None:
        (tmp_path / ".git").mkdir()
        monkeypatch.setattr(updater_module, "Thread", _SyncThread)
        ran:list = []

        updater = Updater(str(tmp_path), "dwomble", "PluginLib-git-extra")
        updater.delay = 0
        updater.check_for_update(Version("0.0.0"), extra=lambda: ran.append(1))

        assert ran == [1]

class TestUpdaterExtra:

    def test_extra_runs_with_check(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setattr(updater_module, "Thread", _SyncThread)
        updater = Updater(str(tmp_path), "dwomble", "PluginLib-extra-runs")
        updater.delay = 0
        monkeypatch.setattr(updater, "get_release", lambda: False)
        ran:list = []

        updater.check_for_update(Version("0.0.0"), extra=lambda: ran.append(1))

        assert ran == [1]

    def test_extra_throttled_with_check(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setattr(updater_module, "Thread", _SyncThread)
        updater = Updater(str(tmp_path), "dwomble", "PluginLib-extra-throttle")
        updater.delay = 0
        monkeypatch.setattr(updater, "get_release", lambda: False)
        ran:list = []

        updater.check_for_update(Version("0.0.0"), extra=lambda: ran.append(1))
        updater.check_for_update(Version("0.0.0"), extra=lambda: ran.append(2))

        assert ran == [1] # second call is inside the interval

    def test_extra_waits_for_delay(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setattr(updater_module, "Thread", _SyncThread)
        updater = Updater(str(tmp_path), "dwomble", "PluginLib-extra-delay")
        monkeypatch.setattr(updater, "get_release", lambda: False)
        events:list = []
        monkeypatch.setattr(updater_module.time, "sleep", lambda s: events.append(('sleep', s)))

        updater.check_for_update(Version("0.0.0"), extra=lambda: events.append(('extra', None)))

        assert events == [('sleep', updater.delay), ('extra', None)]

class TestUpdaterInstall:
    def test_clear_backup(self, tmp_path) -> None:
        (tmp_path / "updates").mkdir()
        (tmp_path / "updates" / "backup").mkdir()
        (tmp_path / "updates" / "backup" / "stale.txt").write_text("from a previous update")

        updater:Updater = _make_updater_with_zip(tmp_path, {"load.py": "new code"})
        updater.install()

        assert not (tmp_path / "updates" / "backup" / "stale.txt").exists()

    def test_backup(self, tmp_path) -> None:
        (tmp_path / "old_module.py").write_text("stale code")
        (tmp_path / ".git").mkdir()
        (tmp_path / ".git" / "HEAD").write_text("ref: refs/heads/master")

        updater:Updater = _make_updater_with_zip(tmp_path, {"load.py": "new code", "version": "1.2.3"})
        updater.install()

        assert not (tmp_path / "old_module.py").exists()
        assert not (tmp_path / ".git").exists()
        assert (tmp_path / "updates" / "backup" / "old_module.py").read_text() == "stale code"
        assert (tmp_path / "updates" / "backup" / ".git" / "HEAD").exists()
        assert (tmp_path / "load.py").read_text() == "new code"

    def test_directory_preservation(self, tmp_path) -> None:
        """ Don't destroy data directories. """
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "state.json").write_text('{"cmdr": "test"}')

        updater:Updater = _make_updater_with_zip(tmp_path, {"load.py": "new code"})
        zip_name:str = os.path.basename(updater.zip_downloaded)
        updater.install(["data"])

        assert (tmp_path / "data" / "state.json").read_text() == '{"cmdr": "test"}'
        assert not (tmp_path / "updates" / "backup" / "data").exists()
        assert (tmp_path / "updates" / zip_name).exists()

RELEASES:str = "https://api.github.com/repos/dwomble/EDMC-DummyPlugin/releases"

def _release(tag:str, prerelease:bool = False) -> dict:
    return {'tag_name': tag, 'draft': False, 'prerelease': prerelease, 'body': '',
            'assets': [{'browser_download_url': f"https://example.invalid/{tag}.zip"}]}

class TestUpdaterPrerelease:

    def test_default_queries_latest(self, tmp_path) -> None:
        updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
        mock_requests.queue_response("get", mock_requests.MockResponse(json_data=_release("v1.2.0")), url=f"{RELEASES}/latest")

        assert updater.get_release()
        assert updater.update_version == Version("1.2.0")

    def test_default_ignores_prerelease(self, tmp_path) -> None:
        updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
        mock_requests.queue_response("get", mock_requests.MockResponse(json_data=_release("v1.3.0-beta", True)), url=f"{RELEASES}/latest")

        assert not updater.get_release()

    def test_accepts_newest_prerelease(self, tmp_path) -> None:
        updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
        updater.accept_prerelease = True
        releases:list = [_release("v1.3.0-beta", True), _release("v1.2.0")]
        mock_requests.queue_response("get", mock_requests.MockResponse(json_data=releases), url=RELEASES)

        assert updater.get_release()
        assert updater.update_version == Version("1.3.0-beta")
        assert updater.download_url == "https://example.invalid/v1.3.0-beta.zip"

    def test_skips_data_releases(self, tmp_path) -> None:
        updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
        updater.accept_prerelease = True
        releases:list = [_release("star-data-v2"), _release("v1.2.0")]
        mock_requests.queue_response("get", mock_requests.MockResponse(json_data=releases), url=RELEASES)

        assert updater.get_release()
        assert updater.update_version == Version("1.2.0")

    def test_no_version_tags(self, tmp_path) -> None:
        updater:Updater = Updater(str(tmp_path), "dwomble", "EDMC-DummyPlugin")
        updater.accept_prerelease = True
        mock_requests.queue_response("get", mock_requests.MockResponse(json_data=[_release("star-data-v2")]), url=RELEASES)

        assert not updater.get_release()

class TestReadVersionFile:
    def test_read_version_file(self, tmp_path) -> None:
        (tmp_path / "version").write_text("1.2.3")
        assert str(read_version_file(str(tmp_path), "0.0.0-dev")) == "1.2.3"

    def test_version_default(self, tmp_path) -> None:
        assert str(read_version_file(str(tmp_path), "0.1.0-dev")) == "0.1.0-dev"

    def test_unparseable_fallback(self, tmp_path) -> None:
        (tmp_path / "version").write_text("not-a-version!!")
        assert str(read_version_file(str(tmp_path), "0.1.0-dev")) == "0.1.0-dev"

    def test_strip_whitespace(self, tmp_path) -> None:
        """ release.yml appends a newline. """
        (tmp_path / "version").write_text("1.2.3\n")
        assert str(read_version_file(str(tmp_path), "0.0.0-dev")) == "1.2.3"

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
