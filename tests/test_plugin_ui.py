"""
Integration test for the dashboard status row: load.py's dashboard_entry()
wired through to UI.update_dashboard() and the mode/pips/badges labels.

Run with:
    .venv/bin/python -m pytest tests/test_dashboard_ui.py -v --tb=short
"""
import json
import pytest

from edmc_data import ( # type: ignore
    FlagsDocked, FlagsLanded, FlagsSupercruise, FlagsInSRV, FlagsLowFuel,
    FlagsOverHeating, FlagsIsInDanger, Flags2OnFoot, Flags2LowHealth
    )

from harness import TestHarness
from config import config # type: ignore
from demoplugin.ui import _MODES, _BADGES

def _label_for(table:list[tuple[str, int, bool]], bit:int, is_flags2:bool = False) -> str:
    """ Whichever label the table associates with a bit -- so a
    test only checks the right rule fired, not its wording. """
    return next(label for label, b, f2 in table if b == bit and f2 == is_flags2)

class TestModeText:
    def test_defaults_to_flying(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._mode_text({}) == "Flying"

    def test_docked(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._mode_text({"Flags": FlagsDocked}) == _label_for(_MODES, FlagsDocked)

    def test_landed(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._mode_text({"Flags": FlagsLanded}) == _label_for(_MODES, FlagsLanded)

    def test_supercruise(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._mode_text({"Flags": FlagsSupercruise}) == _label_for(_MODES, FlagsSupercruise)

    def test_in_srv(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._mode_text({"Flags": FlagsInSRV}) == _label_for(_MODES, FlagsInSRV)

    def test_on_foot(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._mode_text({"Flags2": Flags2OnFoot}) == _label_for(_MODES, Flags2OnFoot, is_flags2=True)

    def test_on_foot_beats_docked(self, harness:TestHarness) -> None:
        """ Walking around a station concourse is more specific. """
        entry:dict = {"Flags": FlagsDocked, "Flags2": Flags2OnFoot}
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._mode_text(entry) == _label_for(_MODES, Flags2OnFoot, is_flags2=True)

class TestPipsText:

    def test_formats_half_pips(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._pips_text({"Pips": [6, 6, 4]}) == "3/3/2"

    def test_pip_defaults(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._pips_text({}) == "4/4/4"

class TestBadgesText:

    def test_empty(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._badges_text({"Flags": FlagsDocked}) == ""

    def test_single_badge(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._badges_text({"Flags": FlagsLowFuel}) == _label_for(_BADGES, FlagsLowFuel)

    def test_multiple_badges(self, harness:TestHarness) -> None:
        flags:int = FlagsIsInDanger | FlagsOverHeating
        expected:str = "  ".join([_label_for(_BADGES, FlagsIsInDanger), _label_for(_BADGES, FlagsOverHeating)])
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._badges_text({"Flags": flags}) == expected

    def test_checks_flags2_too(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        assert harness.plugin.ui._badges_text({"Flags2": Flags2LowHealth}) == _label_for(_BADGES, Flags2LowHealth, is_flags2=True)

class TestDashboardUI:
    def test_updates_mode(self, harness:TestHarness) -> None:
        harness.fire_dashboard_event({"Flags": FlagsDocked, "Pips": [8, 0, 8]})

        assert harness.plugin.ui is not None
        assert harness.plugin.ui.mode.cget("text") == "Docked"
        assert harness.plugin.ui.pips.cget("text") == "4/0/4"
        assert harness.plugin.ui.badges.cget("text") == ""

    def test_shows_warnings(self, harness:TestHarness) -> None:
        harness.fire_dashboard_event({"Flags": FlagsLowFuel})

        assert harness.plugin.ui is not None
        assert harness.plugin.ui.badges.cget("text") == "Low Fuel"
        assert harness.plugin.ui.badges.grid_info() != {}

        harness.fire_dashboard_event({"Flags": FlagsDocked})
        assert harness.plugin.ui.badges.cget("text") == ""

class TestPanelToggle:
    def test_toggle_swaps_views(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        view = harness.plugin.ui.view
        assert (view.expanded.winfo_manager(), view.collapsed.winfo_manager()) == ("grid", "")

        view.toggle()
        assert (view.expanded.winfo_manager(), view.collapsed.winfo_manager()) == ("", "grid")
        view.toggle()

    def test_toggle_persists_config(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        key:str = f"{harness.plugin.ui.view.key}_hidden"
        harness.plugin.ui.view.toggle()
        try:
            assert config.get_bool(key) is True
        finally:
            harness.plugin.ui.view.toggle()
        assert config.get_bool(key) is False

    def test_dashboard_updates_while_collapsed(self, harness:TestHarness) -> None:
        assert harness.plugin.ui is not None
        harness.plugin.ui.view.toggle()
        try:
            harness.fire_dashboard_event({"Flags": FlagsDocked})
            assert harness.plugin.ui.mode.cget("text") == "Docked"
        finally:
            harness.plugin.ui.view.toggle()

class TestJournalUI:
    def test_handles_journal_entry(self, harness:TestHarness) -> None:
        """ Play a sequence of journal events through the UI. """
        harness.play_sequence('sequence')

        assert harness.plugin.ui is not None
        assert 'StartJump' in harness.plugin.ui.content.get("1.0", "end-1c")
        assert 'ReceiveText' in harness.plugin.ui.content.get("1.0", "end-1c")
        assert 'Undocked' in harness.plugin.ui.content.get("1.0", "end-1c")
        assert 'FSDTarget' in harness.plugin.ui.content.get("1.0", "end-1c")
        assert 'Music' in harness.plugin.ui.content.get("1.0", "end-1c")

class TestEventsWindow:
    def test_lists_newest_first(self, harness:TestHarness) -> None:
        ui = harness.plugin.ui
        assert ui is not None
        for name in ("Undocked", "Music"): harness.fire_event({"event": name})

        ui.show_events()
        assert ui.window is not None
        try:
            tree = ui.window.tree
            assert tree.set(tree.get_children()[0], "event") == "Music"
            assert len(tree.get_children()) == len(ui.events)
        finally:
            ui.window.window.destroy()

    def test_click_shows_details(self, harness:TestHarness) -> None:
        ui = harness.plugin.ui
        assert ui is not None
        ui.show_events()
        assert ui.window is not None
        try:
            harness.fire_event({"event": "FSDTarget", "Name": "Sol"})
            win = ui.window
            iid:str = win.tree.get_children()[0]
            win.show([], 1, win.tree, iid)
            assert json.loads(win.details.get("1.0", "end-1c"))["Name"] == "Sol"
        finally:
            ui.window.window.destroy()

    def test_reopen_reuses_window(self, harness:TestHarness) -> None:
        ui = harness.plugin.ui
        assert ui is not None
        ui.show_events()
        first = ui.window
        ui.show_events()
        assert ui.window is first and first is not None
        first.window.destroy()

        ui.show_events()
        assert ui.window is not first and ui.window is not None
        ui.window.window.destroy()

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
