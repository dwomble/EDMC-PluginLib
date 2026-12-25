"""
General/miscellaneous tests for an EDMC plugin using pytest.

Run with:
    .venv/bin/python -m pytest tests/test_misc.py -v --tb=short

"""
import pytest
import sys
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from types import SimpleNamespace
import json

from harness import TestHarness
from demoplugin.utils.misc import save_json

from .edmc import edmc_data
from .edmc.requests import queue_response, MockResponse
import requests

class TestInitialization:
    """Test basic initialization features."""

    def test_harness_initialization(self, harness:TestHarness) -> None:
        """Test basic harness initialization."""
        assert harness is not None
        assert harness.config.get_str('DummyPlugin_status', default='Disabled') == 'Active'

    def test_plugin_registration(self, harness:TestHarness) -> None:
        """Test that the plugin registered correctly."""

        assert harness.plugin_dir != ""
        assert harness.parent is not None

        assert harness.plugin.plugin_dir == str(harness.plugin_dir)
        assert harness.plugin.frame is not None
        assert harness.plugin.frame.master == harness.parent

    def test_load_state(self, harness:TestHarness) -> None:
        """Test that state files are loaded correctly."""

        assert harness.monitor.state['Credits'] == 1000000
        state_data = harness.load_state('state.json')
        assert state_data is not None
        assert harness.monitor.state['Credits'] == 111111
        assert harness.monitor.state['GameBuild'] == "r324607/r0 "
        assert harness.monitor.state['Captain'] == "Testy"
        assert harness.monitor.state['Horizons'] == True
        assert harness.monitor.state['Odyssey'] == True

class TestConfig:
    """Test mock configuration handling."""

    def test_str(self, harness:TestHarness) -> None:
        """Test strings mock config."""

        harness.config.set('DummyPlugin_strval', "Active")
        assert harness.config.get_str('DummyPlugin_strval', default='None') == 'Active'

    def test_int(self, harness:TestHarness) -> None:
        """Test integer mock config."""

        harness.config.set('DummyPlugin_intval', 42)
        assert harness.config.get_int('DummyPlugin_intval') == 42

    def test_bool(self, harness:TestHarness) -> None:
        """Test boolean mock config."""

        harness.config.set('DummyPlugin_boolval', True)
        assert harness.config.get_bool('DummyPlugin_boolval') == True

    def test_list(self, harness:TestHarness) -> None:
        """Test list mock config."""

        harness.config.set('DummyPlugin_listval', [1, 2, 3])
        assert harness.config.get_list('DummyPlugin_listval') == [1, 2, 3]

    def test_default(self, harness:TestHarness) -> None:
        """Test default values for mock config."""

        assert harness.config.get_str('DummyPlugin_nonexistent', default='None') == 'None'

    def test_del(self, harness:TestHarness) -> None:
        """Test deletes in mock config."""

        harness.config.set('DummyPlugin_strval', "Active")
        assert harness.config.get_str('DummyPlugin_strval', default='None') == 'Active'
        harness.config.delete('DummyPlugin_strval')
        assert harness.config.get_str('DummyPlugin_strval', default='None') == 'None'

class TestWaitForThread:
    """Test waiting on a thread that makes Tk calls."""

    def test_services_tk_calls(self, harness) -> None:
        """A worker's widget calls complete promptly instead of each waiting out tkinter's 1s main loop timeout."""
        lbl:tk.Label = tk.Label(harness.parent)
        done:list = []

        def work() -> None:
            for i in range(3): lbl.configure(text=str(i))
            done.append(lbl.cget('text'))

        thread:threading.Thread = threading.Thread(target=work)
        thread.start()
        start:float = monotonic()

        assert harness.wait_for_thread(thread, 10) is True
        assert monotonic() - start < 0.9
        assert done == ['2']

    def test_returns_false_on_timeout(self, harness) -> None:
        stop:threading.Event = threading.Event()
        thread:threading.Thread = threading.Thread(target=stop.wait)
        thread.start()

        assert harness.wait_for_thread(thread, 0.2) is False

        stop.set()
        thread.join()

class TestSaveJson:
    """Test writing JSON state files."""

    def test_writes_with_kwargs(self, tmp_path) -> None:
        """ The file holds the data, formatted as asked. """
        file = tmp_path / 'state.json'
        save_json(file, {'a': 1, 'b': ['x']}, indent=4)
        assert json.loads(file.read_text()) == {'a': 1, 'b': ['x']}
        assert '\n    "a": 1' in file.read_text()

    def test_writes_utf8(self, tmp_path) -> None:
        """ Non-ASCII text is written as UTF-8 whatever the platform's default encoding. """
        file = tmp_path / 'state.json'
        save_json(file, {'name': 'Ōkami'}, ensure_ascii=False)
        assert json.loads(file.read_bytes().decode('utf-8')) == {'name': 'Ōkami'}

    def test_unserialisable_keeps_previous(self, tmp_path) -> None:
        """ Data json can't write leaves the last save whole, or no file at all. """
        file = tmp_path / 'state.json'
        with pytest.raises(TypeError):
            save_json(file, {'a': object()})
        assert not file.exists()

        save_json(file, {'a': 1})
        with pytest.raises(TypeError):
            save_json(file, {'a': 1, 'b': object()})
        assert json.loads(file.read_text()) == {'a': 1}

class TestStopLookups:
    """Test stopping autocompleter lookup pools."""

    def test_stops_loaded_pools(self, harness, monkeypatch) -> None:
        pool:ThreadPoolExecutor = ThreadPoolExecutor(max_workers=1)
        mod = SimpleNamespace(Autocompleter=SimpleNamespace(_LOOKUP_EXECUTOR=pool))
        monkeypatch.setitem(sys.modules, 'fake.th.autocompleter', mod)
        monkeypatch.setattr(TestHarness, '_lookup_pools', [])

        TestHarness.stop_lookups()

        with pytest.raises(RuntimeError): pool.submit(int)

    def test_keeps_unloaded_pools(self, harness, monkeypatch) -> None:
        pool:ThreadPoolExecutor = ThreadPoolExecutor(max_workers=1)
        mod = SimpleNamespace(Autocompleter=SimpleNamespace(_LOOKUP_EXECUTOR=pool))
        monkeypatch.setitem(sys.modules, 'fake.th.autocompleter', mod)
        monkeypatch.setattr(TestHarness, '_lookup_pools', [])

        TestHarness.reset_instance()
        monkeypatch.delitem(sys.modules, 'fake.th.autocompleter')
        TestHarness.stop_lookups()

        with pytest.raises(RuntimeError): pool.submit(int)

class TestHTTPRequests:
    """Test mock and live HTTP requests."""

    def test_mock_http_requests(self, harness:TestHarness) -> None:
        """Test that mock requests work."""

        queue_response('get', MockResponse(200, url='https://testy.com/file.txt', json_data={'result': 'success'}),
                                           url='https://testy.com/file.txt')

        # This is just a smoke test to ensure the request machinery is working.
        response = requests.get('https://testy.com/file.txt')
        assert response.status_code == 200

    @pytest.mark.live_requests
    def test_live_http_requests(self, harness:TestHarness) -> None:
        """Test that live requests work."""
        if not harness.live_requests:
            pytest.skip("Live requests not enabled for this test.")

        # This is just a smoke test to ensure the request machinery is working.
        response = requests.get('https://www.python.org')
        assert response.status_code == 200

    def test_mock_capi_event(self, harness) -> None:
        """ Test a capi event is processed and saved correctly. """
        from load import capi_fleetcarrier, carrier

        # Load a minimalist sample CAPI json and verify it doesn't fail.
        capi_data:dict = harness.get_config_data('capi_data.json')
        assert capi_data is not None
        capi_fleetcarrier(capi_data)
        assert carrier.data is not None
        assert carrier.data == capi_data

class TestJournalEvents:
    """ Test journal event handling and state updates."""

    def test_null_event(self, harness) -> None:
        """ Just a music event to test the machinery of loading and playing events. """
        from load import journal

        harness.load_events("journal_events.json")
        harness.play_sequence("null", 0.1)
        assert journal.cmdr == "Testy"
        assert journal.is_beta == False

    def test_startup_events(self, harness) -> None:
        """ Test a sequence of journal events are processed and saved correctly. """
        from load import journal

        harness.load_events("journal_events.json")
        harness.play_sequence("startup", 0.1)

        assert journal.cmdr == "Someone"
        assert journal.is_beta == False
        assert journal.system == "Bleae Thua ED-D c12-5"

    def test_cargo_event_state(self, harness) -> None:
        """ Test cargo events. Verify the cargo count is updated in the state and the Cargo.json is saved. """

        amt:int = 1298
        assert harness.monitor.state['Cargo']['steel'] == 0
        harness.load_events("journal_events.json", count=amt, price=4179)
        harness.play_sequence("cargo", 0.1)

        assert harness.monitor.state['Cargo']['steel'] == amt

    def test_cargo_event_json(self, harness) -> None:
        """ Test cargo events. Verify the cargo count is updated in the state and the Cargo.json is saved. """

        amt:int = 1298
        harness.load_events("journal_events.json", count=amt, price=4179)
        harness.play_sequence("cargo", 0.1)

        with open(str(harness.plugin_dir / "journal_folder" / "Cargo.json"), 'r') as file:
            content = json.load(file)
        assert content.get('Inventory', [])[0].get('Name') == "steel"
        assert content.get('Inventory', [])[0].get('Count') == amt

    def incomplete_test_backpack_event(self, harness) -> None:
        """ Test backpack events. Verify the cargo count is updated in the state and the Backpack.json is saved. """

        seq:dict = harness.load_events("journal_events.json")
        harness.play_sequence("backpack", 0.1)

        assert harness.monitor.state['Backpack']['Data']['??'] == 0

        with open(str(harness.plugin_dir / "journal_folder" / "Backpack.json"), 'r') as file:
            content = file.read()
        assert content == seq['backpack'][0]

    def test_event_sequence(self, harness) -> None:
        """ Test a sequence of journal events are processed and saved correctly. """
        from load import journal

        harness.load_events("journal_events.json")
        harness.play_sequence("jump", 0.1)

        assert journal.cmdr == "Testy"
        assert journal.is_beta == False
        assert journal.system == "Bleae Thua ED-D c12-5"
        assert journal.entry['event'] == "NavBeaconScan"

    @pytest.mark.slow
    def test_manual_only(self, harness) -> None:
        """ A demo slow test that won't be run by the unit-testing.yml. """
        assert True

class TestDashboardEvents:
    """Test dashboard event handling and state updates."""

    def test_gui_event(self, harness) -> None:
        """ Just a simple dashboard gui event. """
        from load import dashboard

        harness.fire_dashboard_event({"GuiFocus": edmc_data.GuiFocusGalaxyMap})

        assert dashboard.cmdr == "Testy"
        assert dashboard.is_beta == False
        assert dashboard.entry['GuiFocus'] == edmc_data.GuiFocusGalaxyMap

    def test_flags_event(self, harness) -> None:
        """ Just a simple dashboard flags event. """
        from load import dashboard

        harness.fire_dashboard_event({"Flags": edmc_data.FlagsShieldsUp | edmc_data.FlagsSupercruise})

        assert dashboard.cmdr == "Testy"
        assert dashboard.is_beta == False
        assert dashboard.entry['Flags'] & edmc_data.FlagsShieldsUp == edmc_data.FlagsShieldsUp
        assert dashboard.entry['Flags'] & edmc_data.FlagsSupercruise == edmc_data.FlagsSupercruise
        assert dashboard.entry['Flags'] & edmc_data.FlagsFlightAssistOff != edmc_data.FlagsFlightAssistOff

    def test_flags2_event(self, harness) -> None:
        """ Just a simple dashboard flags2 event. """
        from load import dashboard

        harness.fire_dashboard_event({"Flags2": edmc_data.Flags2OnFoot | edmc_data.Flags2LowOxygen})

        assert dashboard.cmdr == "Testy"
        assert dashboard.is_beta == False
        assert dashboard.entry['Flags2'] & edmc_data.Flags2OnFoot == edmc_data.Flags2OnFoot
        assert dashboard.entry['Flags2'] & edmc_data.Flags2LowOxygen == edmc_data.Flags2LowOxygen
        assert dashboard.entry['Flags'] & edmc_data.Flags2OnFootInHangar != edmc_data.Flags2OnFootInHangar

class TestOverlay:
    """Test overlay functionality."""

    @pytest.mark.overlay('None')
    def test_no_overlay(self, harness:TestHarness, monkeypatch) -> None:
        """Ensure overlay is not present when overlay mode is disabled."""
        from load import get_overlay
        assert get_overlay(False) == None

    @pytest.mark.overlay('Legacy')
    def test_legacy_overlay(self, harness:TestHarness, monkeypatch) -> None:
        """Ensure overlay is not present when overlay mode is disabled."""
        from load import get_overlay
        assert get_overlay(False) is not None

    @pytest.mark.overlay('Modern')
    def test_modern_overlay(self, harness:TestHarness, monkeypatch) -> None:
        """Ensure overlay is not present when overlay mode is disabled."""
        from load import get_overlay
        assert get_overlay(True) is not None

    def test_overlay_functionality(self, harness:TestHarness, monkeypatch) -> None:
        """ Test overlay functionality. """
        from load import get_overlay
        overlay = get_overlay(True)
        if not overlay:
            pytest.skip("Overlay not available for this test.")

        overlay.send_message(1, "Test message", "#fFffff", 'normal')
        assert getattr(overlay, 'messages', {}).get(1) == [1, 'Test message', '#fFffff', 'normal', {}]

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
