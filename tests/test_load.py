"""
Unit test for load.py's VERSION handling: resolved from a "version" file (the
same file CI's release.yml stamps and Updater.install() writes) rather than a
hardcoded string, exposed as load.VERSION for plugin-browser tooling.

Run with:
    .venv/bin/python -m pytest tests/test_load.py -v --tb=short
"""
import pytest

def test_plugin_reads_version(harness, tmp_path) -> None:
    (tmp_path / "version").write_text("9.9.9")

    from load import plugin_start3, plugin as initial
    assert initial.version == "0.0.0"

    plugin_start3(str(tmp_path))

    from load import plugin
    assert plugin.version == "9.9.9"

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
