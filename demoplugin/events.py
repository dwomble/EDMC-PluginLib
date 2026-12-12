"""
A window listing recent journal events, showing a clicked event's details.
"""
import json
from datetime import datetime, timezone
import tkinter as tk
from tkinter import ttk

import demoplugin.utils.th as th
from demoplugin.utils.treeviewplus import TreeviewPlus

MAX_EVENTS:int = 200
JOURNAL_FORMAT:str = "%Y-%m-%dT%H:%M:%SZ"
DISP_FORMAT:str = "%m-%d %H:%M:%S"

def local_time(event:dict) -> str:
    """ An event's UTC timestamp in local display form """
    ts:datetime = datetime.strptime(event['timestamp'], JOURNAL_FORMAT)
    return ts.replace(tzinfo=timezone.utc).astimezone().strftime(DISP_FORMAT)

class EventsWindow:
    """ Recent journal events, newest first, with the clicked event's JSON below """

    def __init__(self, parent:tk.Misc, events:list) -> None:
        self.rows:dict[str, dict] = {}
        self.window:th.TopLevel = th.TopLevel(parent.winfo_toplevel())
        self.window.title("PluginLib Demo – Recent Events")
        self.window.geometry("520x520")
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(0, weight=1)
        self.window.rowconfigure(1, weight=1)

        frm:th.Frame = th.Frame(self.window)
        frm.grid(row=0, column=0, sticky=tk.NSEW, padx=5, pady=(5, 0))
        frm.columnconfigure(0, weight=1)
        frm.rowconfigure(0, weight=1)

        self.tree:TreeviewPlus = TreeviewPlus(frm, callback=self.show, datetime_format=DISP_FORMAT, columns=("time", "event"),
                                              show="headings", selectmode=tk.BROWSE)
        self.tree.heading("time", text="Time", anchor=tk.W, sort_by="datetime")
        self.tree.heading("event", text="Event", anchor=tk.W, sort_by="name")
        self.tree.column("time", width=120, stretch=False)
        self.tree.grid(row=0, column=0, sticky=tk.NSEW)

        sb:ttk.Scrollbar = ttk.Scrollbar(frm, orient=tk.VERTICAL, command=self.tree.yview)
        sb.grid(row=0, column=1, sticky=tk.NS)
        self.tree.configure(yscrollcommand=sb.set)

        self.details:th.Text = th.Text(self.window, wrap=tk.NONE, height=12)
        self.details.grid(row=1, column=0, sticky=tk.NSEW, padx=5, pady=5)

        for event in events: self.add(event)

    def add(self, event:dict) -> None:
        """ Insert an event at the top, dropping the oldest beyond MAX_EVENTS """
        iid:str = self.tree.insert("", 0, values=(local_time(event), event.get('event', '')))
        self.rows[iid] = event

        if len(self.rows) <= MAX_EVENTS: return

        oldest:str = next(iter(self.rows)) # by arrival, since the list may be re-sorted
        self.tree.delete(oldest)
        self.rows.pop(oldest)

    def show(self, values:list, column:int, tree:TreeviewPlus, iid:str) -> None:
        """ Show the clicked event's full JSON """
        self.details.delete("1.0", tk.END)
        self.details.insert("1.0", json.dumps(self.rows.get(iid, {}), indent=2))

    def is_open(self) -> bool:
        """ Whether the window still exists """
        return bool(self.window.winfo_exists())
