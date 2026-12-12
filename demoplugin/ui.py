"""
A dummy plugin for testing and illustrative purposes.
"""
import tkinter as tk
from tkinter import font

import edmc_data as ed # type: ignore

import demoplugin.utils.th as th
from demoplugin.events import EventsWindow, MAX_EVENTS, local_time

MAX_HEIGHT:int = 100 # Pixels
BADGE_COLOR:str = "orange" # reads well in both light and dark theme

# (label, bit, is_flags2) -- first match in order wins
_MODES:list[tuple[str, int, bool]] = [
    ("On Foot", ed.Flags2OnFoot, True),
    ("In SRV", ed.FlagsInSRV, False),
    ("In Fighter", ed.FlagsInFighter, False),
    ("Docked", ed.FlagsDocked, False),
    ("Landed", ed.FlagsLanded, False),
    ("Jumping", ed.FlagsFsdJump, False),
    ("FSD Charging", ed.FlagsFsdCharging, False),
    ("Mass Locked", ed.FlagsFsdMassLocked, False),
    ("FSD Cooldown", ed.FlagsFsdCooldown, False),
    ("Scooping Fuel", ed.FlagsScoopingFuel, False),
    ("Supercruise", ed.FlagsSupercruise, False),
]

_FOCUS:dict[int, str] = {
    ed.GuiFocusNoFocus: "",
    ed.GuiFocusInternalPanel: "Internal",
    ed.GuiFocusExternalPanel: "External",
    ed.GuiFocusCommsPanel: "Comms",
    ed.GuiFocusRolePanel: "Role",
    ed.GuiFocusStationServices: "Station",
    ed.GuiFocusGalaxyMap: "Galaxy Map",
    ed.GuiFocusSystemMap: "System Map",
    ed.GuiFocusOrrery: "Orrery",
    ed.GuiFocusFSS: "FSS",
    ed.GuiFocusSAA: "SAA",
    ed.GuiFocusCodex: "Codex"
}

# (label, bit, is_flags2) -- shown, in order, only while true
_BADGES:list[tuple[str, int, bool]] = [
    ("Gear Down", ed.FlagsLandingGearDown, False),
    ("Cargo Scoop", ed.FlagsCargoScoopDeployed, False),
    ("In Danger", ed.FlagsIsInDanger, False),
    ("Interdicted", ed.FlagsBeingInterdicted, False),
    ("Low Fuel", ed.FlagsLowFuel, False),
    ("Overheating", ed.FlagsOverHeating, False),
    ("Low Health", ed.Flags2LowHealth, True),
    ("Low O2", ed.Flags2LowOxygen, True),
    ("Handbrake On", ed.FlagsSrvHandbrake, False)
]
class UI:
    """
    It just creates a scrollable frame and writes events into it.

    It can also serve as a template for a new plugin.
    """

    def __init__(self, parent:tk.Frame, version:str) -> None:
        self.events:list[dict] = []
        self.window:EventsWindow|None = None
        self.frame:th.Frame = th.Frame(parent)
        self.frame.grid(row=2, column=0, sticky=tk.NSEW)
        self.frame.columnconfigure(0, weight=1)

        # Create a collapsible frame with a collapsed header view and a full view
        self.view:th.Collapsible = th.Collapsible(self.frame, movable=True)
        expanded:th.Frame = self.view.expanded
        collapsed:th.Frame = self.view.collapsed
        collapsed.columnconfigure(0, weight=1)

        # Configure the collapsed view
        title:th.Label = th.Label(collapsed, text="PluginLib Demo")
        fnt:font.Font = font.Font(font=title.cget("font"))
        fnt.configure(weight="bold")
        title.configure(font=fnt)
        title.grid(row=0, column=0, sticky=tk.W)

        # Configure the expanded view for the full plugin
        th.Label(expanded, text="PluginLib Demo", font=fnt).grid(row=0, column=0, columnspan=2, sticky=tk.W)
        th.Button(expanded, text="🔎", width=3, command=self.show_events).grid(row=0, column=2, sticky=tk.E)
        self.view.button("hide", column=3) # line up with the badges column rather than the default far right
        expanded.columnconfigure(0, weight=1)

        # Create an events frame
        efr:th.Frame = th.Frame(expanded)
        efr.grid(row=1, column=0, columnspan=4, sticky=tk.EW)
        efr.columnconfigure(0, weight=1)
        efr.columnconfigure(1, weight=1)
        efr.columnconfigure(2, weight=1)
        efr.columnconfigure(3, weight=1)

        # Dashboard status row: mode, pips, badges
        row:int = 0
        self.mode:th.Button = th.Button(efr, text="", width=13)
        th.Tooltip(self.mode, "Mode flags")
        self.mode.grid(row=row, column=0, padx=(0, 2), sticky=tk.W)
        self.gui:th.Button = th.Button(efr, text="", width=13)
        th.Tooltip(self.gui, "GUI Focus")
        self.gui.grid(row=row, column=1, padx=2, sticky=tk.W)
        self.pips:th.Button = th.Button(efr, text="", width=13)
        th.Tooltip(self.pips, "Pips")
        self.pips.grid(row=row, column=2, padx=2, sticky=tk.W)
        self.badges:th.Button = th.Button(efr, text="", width=13)
        th.Tooltip(self.badges, "Warning flags")
        self.badges.grid(row=row, column=3, padx=(2, 0), sticky=tk.W)

        # Scrollable display frame
        row += 1
        self.panel:th.ScrollableFrame = th.ScrollableFrame(efr, maxheight=MAX_HEIGHT)
        self.panel.grid(row=row, column=0, columnspan=4, sticky=tk.EW)
        self.panel.interior.columnconfigure(0, weight=1)

        # Content of the scrollable frame
        self.content:th.Text = th.Text(self.panel.interior, wrap=tk.WORD)
        self.content.grid(row=0, column=0)

    def add_entry(self, event:dict) -> None:
        """ Add a new entry to the scrollable frame. """
        self.content.insert("1.0", f"{local_time(event)}: {event['event']}\n")
        self.events = (self.events + [event])[-MAX_EVENTS:]
        if self.window and self.window.is_open(): self.window.add(event)

    def show_events(self) -> None:
        """ Open the recent events window, or raise it if already open """
        if self.window and self.window.is_open():
            self.window.window.lift()
            return

        self.window = EventsWindow(self.frame, self.events)

    def update_dashboard(self, entry:dict) -> None:
        """ Refresh the mode/pips/badges row from a Status.json entry. """
        self.mode.configure(text=self._mode_text(entry))
        self.gui.configure(text=self._gui_text(entry))
        self.pips.configure(text=self._pips_text(entry))
        self.badges.configure(text=self._badges_text(entry))

    def _mode_text(self, entry:dict) -> str:
        """ One word for where/what you're in -- first match wins. """
        flags:int = entry.get('Flags', 0)
        flags2:int = entry.get('Flags2', 0)
        for label, bit, is_flags2 in _MODES:
            if (flags2 if is_flags2 else flags) & bit:
                return label
        return "Flying"

    def _gui_text(self, entry:dict) -> str:
        """ GUI Focus"""
        return _FOCUS[entry.get('GuiFocus', ed.GuiFocusNoFocus)]

    def _pips_text(self, entry:dict) -> str:
        """ Sys/Eng/Wep in whole pips -- Status.json stores half-pips. """
        pips:list = entry.get('Pips', [8, 8, 8]) # raw units are half-pips
        return "/".join(str(p // 2) for p in pips)

    def _badges_text(self, entry:dict) -> str:
        """ Space-joined warnings, or "" when nothing is wrong. """
        flags:int = entry.get('Flags', 0)
        flags2:int = entry.get('Flags2', 0)
        active:list[str] = [
            label for label, bit, is_flags2 in _BADGES
            if (flags2 if is_flags2 else flags) & bit
        ]
        return "  ".join(active)
