# EDMC Plugin Test Harness

This is a unit testing tool for EDMC plugins that mocks up EDMC functionality in order to run `pytest` unit tests in a headless environment without modifying the plugin.

## Features

* Journal event replay, with customization
* Mock state handling
* Mock EDMC config
* Mock ED logging
* Mock l10n translation
* Mock CAPI event handling
* Mock EDMC Overlay
* Mock HotKeys
* Mock clipboard
* Mock (or live) HTTPS requests
* Mock dashboard event replay
* Deterministic Tk `after()` scheduling

## Getting Started

1. Extract the code into a `tests` folder within your plugin directory
1. Create a `venv` and install the dependencies
1. Edit the sections of `conftest.py` marked `PLUGIN` to match your plugin's startup and configuration needs
1. Write a first test that takes the `harness` fixture to confirm your plugin starts with the harness
1. Start writing and running tests

The demo plugin's `load.py` and the `test_*.py` files here act as worked examples. If, like me, you work best from example, the following plugins use the harness:

* [Neutron Dancer](https://github.com/dwomble/EDMC-NeutronDancer)
* [Explorer Lite](https://github.com/dwomble/EDMC-ExplorerLite)
* [BGS-Tally](https://github.com/aussig/BGS-Tally/tree/feature/Issue-454/test-harness)
* [EDMC Mining Analytics](https://github.com/SweetJonnySauce/EDMC-Mining-Analytics)

## Components

### Harness

`harness.py` does the actual initialization of EDMC. It uses some actual EDMC modules and some mock modules from the `edmc` folder.

The harness provides a mock EDMC config object loaded from `config/config.toml` and a journal event replay capability.

Journal records can be loaded from a json or log file using `load_events` and then called individually with `fire_event` or in sequence with `play_sequence`. The journal record processing supports "f" strings and time deltas so that they can be customized/maintained without continual editing.

```python
load_events(source:str, **kwargs) -> dict[str, list[dict]]:
fire_event(event:dict, state:dict = {}) -> None:
play_sequence(name:str, delay:float = 0.2, state:dict = {}) -> None:
```

Other harness methods worth knowing:

* `wait_for_thread(thread, timeout_s=30)` runs Tk's main loop until a thread ends. Use it instead of `thread.join()` for threads that touch widgets; tkinter otherwise stalls their Tk calls while the main thread is blocked.
* `assert_no_unhandled_exceptions()` fails the test if a background thread, or an `after()`/`after_idle()` callback run by the harness scheduler, raised an exception nothing caught.
* `set_requests_mode(live)`, `set_overlay_mode(which)` and `set_edmc_config(file)` change those settings partway through a test.

### conftest.py

`conftest.py` wires the harness to your plugin through pytest fixtures. `PLUGIN` sections are plugin-specific and need modifying for your plugin.

* `harness`: starts your plugin through `load.py`'s `plugin_start3` and `plugin_app` just as EDMC would, sets `harness.plugin`, and registers the journal and dashboard handlers. Most tests use this.
* `base_harness`: is called by `harness`. It unloads the plugin's modules (`reset_plugin_modules()`), then builds a fresh `TestHarness` with live requests and overlay mode taken from the test's markers. It can be used directly for tests that need Tk or the EDMC mocks but not the full plugin.
* `pre_start`: can be overridden in a test file to run setup after the harness exists but before the plugin starts, e.g. setting a config value the plugin reads at startup. It returns a function taking `(request, harness)`.
* `mock_requests`: every test starts with mocked requests, an empty response queue and empty `calls`, including tests that use no harness.
* `stop_workers`: at teardown, wakes and joins any worker threads your plugin started, so none outlive the test. `time.sleep` is patched once at import so sleeping workers end as soon as it's set.
* `LIVE_MARKS` and `OVERLAY` (`PLUGIN` constants): the markers that switch a test to live requests, and the overlay mode used when a test has no `overlay` marker.

### Test files

Test files and data live in the `/tests` folder which is where your plugin will look for, and write, files by default. This makes it easy to use test-specific data files and avoids live files being overwritten during testing.

Unit tests exist in files that start `test_`. A test takes the `harness` or `base_harness` fixture from `conftest.py` rather than building its own, so every test file starts from the same setup. Variations come from markers (`live_requests`, `overlay`) and `pre_start` overrides, both visible where they're used.

Prior to loading a plugin it may be desirable to copy standardized versions of any save files to ensure consistent initial conditions; do this in the `PLUGIN` step of the `harness` fixture.

### Writing tests

At their most basic a test is just a matter of calling a plugin function and verifying the result or that the outcome is as expected.

Testing can get quite sophisticated. The journal replay can run through sequences of hundreds of journal events; the mock requests object can respond to and return test data; and pytest's monkeypatch can intercept individual functions to monitor/alter plugin features.

When writing tests it's important to keep each test independent of the ones before it, or tests that pass on their own will fail when run together. To this end:

* Use the harness mocks rather than `MagicMock` wherever possible: queue HTTP responses with `queue_response`, check overlay output in the mock overlay's `messages`/`shapes`, check scheduled Tk callbacks with the harness scheduler, and assert on real widgets.
* Never assign a mock straight onto a plugin object (`plugin.save = MagicMock()`); nothing undoes it. Use `monkeypatch.setattr` or `patch(...)` as a context manager, which restore the original.
* Start from known data: delete whatever files your plugin saves before each test (see the PLUGIN step in `conftest.py`).
* Don't carry singletons or module-level state between tests. `base_harness` handles this at the start of every test: `reset_plugin_modules()` unloads every module loaded from the plugin's own files (everything outside `tests/` and hidden folders such as `.venv`), so the next import is fresh.
* After that reset, `load.py` imports fresh copies, so an object a test file imported at the top (e.g. `from myplugin.context import Context`) is no longer the one the plugin uses. Reach plugin state through `harness.plugin`, or import inside the fixture or test after the reset. A module imported at the top stays consistent with classes imported alongside it, so patch it as an object (`monkeypatch.setattr(module, 'name', ...)`), not by dotted string, which imports the fresh copy.

### Running tests

Setup a python virtual environment and install `pytest`. You can then run `pytest` from the command line or from within an IDE such as VS Code.

The markers are defined in `pytest.ini`. `slow` and `manual_only` tests are skipped by the GitHub automation; to run the same fast suite locally:

```bash
.venv/bin/python -m pytest -m "not slow and not manual_only" -c tests/pytest.ini
```

### Debugging tests

If you install the python debugger you can run the tests with the debugger enabling breakpoints, inspecting variables, and stepping through code. With an IDE such as VS Code tests can be directly run using the python debugger to step through sections.

### Test coverage

`pytest-cov` enables code coverage. In VS Code which lines have, and have not, been executed are highlighted. From the command line, for example:

```bash
.venv/bin/python -m pytest -m "not slow and not manual_only" -c tests/pytest.ini --cov=load --cov=demoplugin --cov-branch
```

```text
---------- coverage: platform darwin, python 3.14.3-final-0 ----------
Name                                                Stmts   Miss Branch BrPart  Cover
-------------------------------------------------------------------------------------
demoplugin/ui.py                                       77      0      4      0   100%
demoplugin/utils/debug.py                              24      8      2      0    62%
demoplugin/utils/overlay.py                            99     24     16      1    75%
demoplugin/utils/th/collapsible.py                     56      0      6      0   100%
demoplugin/utils/th/scrollableframe.py                134     12     40      4    87%
demoplugin/utils/updater.py                           191     28     42      8    83%
load.py                                                93      7      8      2    89%
...
```

## Directories

The test environment is entirely contained within the `/tests` directory.

### /tests/config

This folder is used for test configuration files, including `config.toml`, which holds the EDMC config items (see Mock EDMC Config below).

### /tests/journal_config

This folder is used for test journal files including journal event files that can be replayed and test configuration files for the "special" `.json` files ED creates (`Cargo.json`, `Market.json`, `Status.json` etc.)

Most of the "special" files are replacements for the journal events. For example, the journal `Market` event is empty except for station information. All the details are written to `Market.json`. This means the harness can't populate them, hence the need to copy pre-defined versions for tests that require them. Cargo is a slight exception in that the harness will update `Cargo.json` based on cargo transfer events.

### /tests/journal_folder

The mock ED journal folder (`monitor.currentdir`) the plugin reads the "special" files from. The harness copies them here from `journal_config` when it starts, and writes updates here, e.g. `Cargo.json`.

### /tests/edmc

This contains live and mock edmc modules used to emulate EDMC so the plugin can run standalone from EDMC.

### Others

Other folders created by the plugin for saving data will be created in `/tests` to avoid overwriting or corrupting files in the main plugin directory.

## Tips and Tricks

### Plugin config

It's often desirable to use a consistent configuration for testing. This can be achieved by storing a standard version in `config` and copying it to wherever your plugin looks for it prior to startup e.g.

```python
   shutil.copy(Path(__file__).parent / "config" / "colonisation_init.json",  Path(__file__).parent / "otherdata" / "colonisation.json")
```

### Mock EDMC Config

The harness mocks the EDMC config and loads `config/config.toml` as an initial config. If you create a `config/config_init.toml` the harness will start each test by copying this file to `config.toml`.

If you want to use an entirely different config for a specific test call `set_edmc_config(file)` with a `.toml` or `.json` file in `config/`.

### Mock HTTP Requests

By default these are mocked and what they return can be set by using `queue_response`:

```python
queue_response(method:str, response: MockResponse, url:str|None = None, sticky:bool = False)
```

* `sticky` indicates the response should be for all matching requests, otherwise it's returned just once
* `url` will match only requests with the appropriate method and matching url. If left blank any request will be matched regardless of url.

For example:

```python
from datetime import datetime, UTC
from tests.edmc.requests import queue_response, MockResponse

# A mock response for the galaxy tick query
queue_response('get',
               MockResponse(200,
                            url='http://tick.infomancer.uk/galtick.json',
                            json_data={"lastGalaxyTick":f"{datetime.now(UTC).isoformat(timespec='milliseconds').replace('+00:00', 'Z')}"}),
                            sticky=True)
```

Requests can be made *live* in any of the following ways:

1. Adding the decorator `@pytest.mark.live_requests` to a test function, good for a single test (`LIVE_MARKS` in `conftest.py` lists the markers that count)
1. Calling `set_requests_mode(True)` on the harness, good for changing the mode partway through a test
1. Initializing the harness object with the parameter `live_requests=True`, if you build a `TestHarness` yourself

### Mock Journal Events

A journal event can be mocked simply by calling `journal_entry` in your plugin but the test harness provides a more sophisticated solution that handles a lot of the work for you.

It works as follows:

1. Sequences of journal events are loaded from a `json` or `log` file using `load_events`
1. The plugin's journal handling function is registered with the harness using `register_journal_handler`
1. A test can then fire individual events with `fire_event` or replay an entire sequence with `play_sequence`

Events fired this way will be given a current timestamp if there is no `timestamp` field, and the event file can contain `f` strings enabling variable data or specific timing.

Customisation options include:

* `now:` or `delta:<int>` will be replaced by the current datetime or the current datetime plus a number of seconds respectively
* `params.<param>` any named parameter passed to the `load_events` function.
* any variable in the harness, as `self.<attribute>`, e.g. `{self.plugin.somevar}`; the f-string is evaluated inside the harness

For example:

```json
{
    "startup": [
        { "event":"Startup", "System":"Sol", "Body":"Earth", "BodyID":3 }
    ],
   "carrier_events": [
        { "timestamp": "delta:-900", "event":"CarrierJumpRequest", "CarrierType":"FleetCarrier", "CarrierID":"{self.plugin.fleet_carrier.overview.get(\"carrier_id\")}", "SystemName":"Aparui", "Body":"Aparui 1", "SystemAddress":1956293399241, "BodyID":"{params.BodyId}", "DepartureTime":"delta:-1"},
        { "event":"CarrierLocation", "CarrierType":"FleetCarrier", "CarrierID":"{self.plugin.fleet_carrier.overview.get(\"carrier_id\")}", "StarSystem":"Aparui", "SystemAddress":1956293399241, "BodyID":"{params.BodyId}" }
   ]
}
```

Two file formats are supported.

1. `.json` data files. These should be a dictionary of lists where the dictionary keys are the action to run and the list is a sequence of log entries.

1. ED journal `.log` files. These can be taken directly from the ED journal folder. All the entries will be loaded and given the action name "default".

### Mock Dashboard Events

It works as follows:

1. Register your dashboard event handling function with the harness using `register_dashboard_handler` (the `harness` fixture does this)
1. A test can then mimic a dashboard event by calling `fire_dashboard_event`

For example:

```python
    harness.register_dashboard_handler(dashboard_entry)
    harness.fire_dashboard_event({"GuiFocus": edmc_data.GuiFocusGalaxyMap})

    harness.fire_dashboard_event({"Flags2": edmc_data.Flags2OnFoot | edmc_data.Flags2LowOxygen})
```

### Testing with and without Overlay

The test harness can be initialized with legacy overlay, modern overlay, or no overlay enabled, making it possible to test how your code works with and without an overlay plugin installed. The modes are:

* `'All'`, `'Any'`, `'Modern'` or `True`: both the legacy and modern overlay mocks are installed
* `'Legacy'`: only the legacy `EDMCOverlay` mock
* `'None'` or `False`: no overlay

Similarly to live and mock HTTP requests, overlay can be set in multiple ways:

1. Adding the decorator `@pytest.mark.overlay` to a test function, good for a single test, e.g. `@pytest.mark.overlay('None')`
1. Setting `OVERLAY` in `conftest.py`, the mode for every test without an `overlay` marker
1. Calling `set_overlay_mode(which)` on the harness, good for changing the mode partway through a test
1. Initializing the harness object with the parameter `overlay`, if you build a `TestHarness` yourself, e.g. `TestHarness(overlay='Modern')`
