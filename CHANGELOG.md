# EDMC-PluginLib Changelog

## Unreleased

### New Features

* `hfplus` has a `'duration'` type that shows seconds as `45m` or `2h 15m`
* New `save_json` writes data as JSON, leaving the previous file whole if the data can't be serialised

## 0.4.0 2026-11-13

### New Features

* Plugin reordering and collapsed view
  * New `th.PluginSlot` to handle plugin reordering
  * New `th.Collapsible` a class to manage a collapsed and expanded view for a plugin and plugin order management.
  * New `th.fit_window` to refit EDMC's main window to a plugin's content when its size changes, e.g. on collapse or expand
* Updater improvements
  * Added an extra hook to the updater to support retrieval of other data
  * Optionally download pre-releases (pre-releases are still ignored by default)
  * No longer checks for updates when the plugin folder is a git checkout
  * Changed dark mode colour of notices and update messages

### Changes

* Improved the test harness setup and teardown to better handle background threads
* Added threaded loading of images in richtext frames
* Implemented non-native progressbar to work with theme

## v0.3.0 2026-10-01

### New Features

* Added `th.Separator`
* Added a scrollable frame that grows with content upto `maxheight` and then displays a scrollbar
* Added mock outfitting

### Changes

* Updated Github VirusTotal action to v2
* Improved `th.Button`'s function and tk compatibility
* Added text property to `th.Tooltip` for better compatibility
* Updated documentation

## v0.2.0 2026-08-28

### New Features

* Made the demo plugin do something slightly useful: a lightweight status mode/pips/alert-badge summary and journal event list

* Added an EDMC theme-aware ttk/tk object library (`th`) including:
  * TopLevel
  * Frame
  * LabelFrame
  * Label
  * Text
  * Entry with placeholder text
  * Entry with autocompletion
  * Button
  * RadioButton
  * Checkbutton
  * Combobox
  * Listbox
  * Scale
  * Spinbox
  * Progressbar
  * Tooltip

### Changes

* The updater now has a configurable re-check frequency limit
* The updater cleans (backs-up) the plugin code before updating
* Added richtext support to tooltips
* Added mock `get_bool` and `get_list` config methods
* Added mock EDMC-Hotkeys support
* Added enable/disable overlay test support
* Improved l10n mock support
* Added mock support for tk clipboard
* `hfplus()` now formats numbers and dates using the process locale (via
  `locale.format_string()`/`:n`) instead of hardcoded comma/period separators

### Bug Fixes

* Fixed various placeholder and autocomplete issues with different EDMC theme modes
* Fixed mode change bug with buttons

## v0.1.0 2026-04-15

### New Features

* Added rich text support to tooltips
* Added theme support to placeholder and autocompleter
* Added `get_bool` and `get_list` to config mocks
* Added enable/disable overlay capability to test harness
* Added hotkey support to mocks

### Changes

* Removed singleton patterns to improve test harness isolation
* Improved example plugin
* Added more tests
* Simplified the updater configuration
* Extended the test/demo plugin
* Documentation updates

### Bug Fixes

* Fixed a config delete bug

## v0.0.1 2026-04-15

Initial release
