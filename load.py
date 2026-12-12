"""
A dummy plugin for testing and illustrative purposes.

It doesn't do anything very useful, but it does implement the plugin interface. It's used to enable unit testing of
the unit test harness making it a test harness test harness.

It could also serve as a template for a new plugin.
It displays journal events as they occur and stores the latest journal, dashboard, and carrier data in global variables for inspection.
"""
import tkinter as tk
from dataclasses import dataclass, field
from typing import Dict
from functools import partial


from companion import CAPIData # type: ignore
import myNotebook as nb # type: ignore

from demoplugin.utils.debug import Debug, catch_exceptions
from demoplugin.utils.updater import Updater, Notices, read_version_file
from demoplugin.utils import th
from demoplugin.ui import UI

PLUGIN_NAME = "DemoPlugin"

GH_OWNER = "dwomble" # Github owner name
GH_PROJECT = 'EDMC-DemoPlugin' #  Github project name
GH_MAIN = "main" # Github main branch name

@dataclass
class Plugin:
    name:str = PLUGIN_NAME
    version:str = "0.0.0"
    plugin_dir:str = ""
    updater:Updater|None = None
    notices:Notices|None = None
    frame:tk.Frame|None = None
    ui:UI|None = None
    notice:th.RichText|None = None
    update_label:th.Label|None = None
    closing:bool = False

@dataclass
class Dashboard:
    cmdr:str = ""
    is_beta:bool = False
    entry:Dict[str, int] = field(default_factory=dict)
    parent:tk.Frame|None = None
    frame:tk.Frame|None = None

@dataclass
class Journal:
    cmdr:str = ""
    is_beta:bool = False
    system:str = ""
    station:str = ""
    entry:Dict[str, int] = field(default_factory=dict)
    state:Dict[str, int] = field(default_factory=dict)

@dataclass
class Carrier:
    data = None

plugin:Plugin = Plugin()
dashboard:Dashboard = Dashboard()
journal:Journal = Journal()
carrier:Carrier = Carrier()

def get_overlay(modern:bool):
    """ Try loading an overlay plugin. Return True if it was successful, False if not. """
    try:
        from EDMCOverlay import edmcoverlay # type: ignore
        if modern:
            from overlay_plugin.overlay_api import define_plugin_group # type: ignore
        return edmcoverlay.Overlay()
    except ImportError:
        pass
    return None

def plugin_start3(plugin_dir):
    """ Load this plugin into EDMC """
    version = read_version_file(plugin_dir, "0.0.0")

    plugin.version = str(version)
    plugin.plugin_dir = plugin_dir
    plugin.updater = Updater(str(plugin.plugin_dir), GH_OWNER, GH_PROJECT)

    # Let's not since this is a dummy plugin
    #plugin.updater.accept_prerelease = config.getbool("accept_prerelease", False)
    #plugin.updater.check_for_update(version)

    plugin.notices = Notices(GH_OWNER, GH_PROJECT, GH_MAIN)
    plugin.notices.check_for_notices()

    return PLUGIN_NAME

def plugin_stop():
    """ EDMC is closing """
    if plugin.updater and plugin.updater.install_update:
        plugin.updater.install(["data"])

    plugin.closing = True

@catch_exceptions
def plugin_app(parent:tk.Frame):
    """ Return a TK Frame for adding to the EDMC main window """
    # An extra unweighted wrapper here would block EDMC's stretch from reaching self.frame's own weighted column
    plugin.ui = UI(parent, plugin.version)
    plugin.frame = plugin.ui.frame

    parent.after(15000, show_notice) # give check_for_notices()'s thread time to land
    parent.after(30000, show_update)

    return plugin.frame

def plugin_prefs(parent:tk.Frame, cmdr:str, is_beta:bool):
    """ Return a TK Frame for adding to the EDMC settings dialog """
    prefs:nb.Frame = nb.Frame(parent)
    return prefs

def prefs_changed(cmdr:str, is_beta:bool) -> None:
    """ Save settings. """
    pass

def journal_entry(cmdr, is_beta, system, station, entry, state):
    """ Parse an incoming journal entry and store the data we need """

    journal.cmdr = cmdr
    journal.is_beta = is_beta
    journal.system = system
    journal.station = station
    journal.entry = entry
    journal.state = state

    if not plugin.ui:
        return

    plugin.ui.add_entry(entry)

def dashboard_entry(cmdr:str, is_beta:bool, entry:dict) -> None:
    """ Handle dashboard state changes """

    dashboard.cmdr = cmdr
    dashboard.is_beta = is_beta
    dashboard.entry = entry

    if plugin.ui:
        plugin.ui.update_dashboard(entry)

def capi_fleetcarrier(data:CAPIData):
    """ Handle Fleet carrier data """

    carrier.data = data

def show_notice() -> None:
    """ Display the pending NOTICES.md entry, if any """
    if not plugin.frame or not plugin.notices or not plugin.notices.pending_notice or plugin.notice is not None:
        return
    notice:str = plugin.notices.pending_notice
    width:int = min(60, max(len(line) for line in notice.split("\n")))
    plugin.notice = th.RichText(plugin.frame, width=width, markdown=notice)
    plugin.notice.bind("<Button-1>", partial(dismiss_notice))
    plugin.notice.grid(row=1, column=0, sticky=tk.EW)

def dismiss_notice(tkEvent=None) -> None:
    """ Hide the notice and never show it again """
    if not plugin.notices or plugin.notice is None:
        return
    plugin.notices.dismiss_notice()
    plugin.notice.destroy()
    plugin.notice = None

def show_update(tries:int = 0) -> None:
    """ Show that a downloaded update will install on exit """
    if not plugin.frame: return

    u:Updater|None = plugin.updater
    ready:bool = bool(u and u.update_available and u.install_update and u.zip_downloaded)

    # The check and download run in the background, so keep looking for a couple of minutes
    if not ready and tries < 12: plugin.frame.after(10000, show_update, tries + 1)
    if not ready or u is None or plugin.update_label is not None: return

    plugin.update_label = th.Label(plugin.frame, text=f"Version {u.update_version} will be installed on exit. Click to cancel.",
                                    anchor=tk.W, justify=tk.LEFT, cursor="hand2")
    if u.releasenotes: th.Tooltip(plugin.update_label, markdown=f"Release notes:\n{u.releasenotes}")
    plugin.update_label.bind("<Button-1>", partial(cancel_update))
    plugin.update_label.grid(row=0, column=0, sticky=tk.EW, padx=5, pady=5)

def cancel_update(tkEvent=None) -> None:
    """ Skip installing the update on exit """
    if not plugin.updater or plugin.update_label is None: return
    plugin.updater.install_update = False
    plugin.update_label.destroy()
    plugin.update_label = None
