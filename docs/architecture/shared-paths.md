# Shared paths

What to use for each recurring need: reuse it, never add a second.
Add a new shared function or widget here in the change that adds it.

- A widget's handler from the app: a `Hook` on its class, plugged in with `wire()` and called when used, never read as a value before it is wired (`tests/test_hooks.py`; never a new `set_*_callback`)
- a flow's access to the app `AppContext` (never one callable per service)
- Session delete `HistoryFlow.delete_sessions(ids)`
- notes `HistoryFlow.save_notes`, labels `LabelsFlow` / `db.labels`
- confirm `popups.confirm_popup` (`ctx.confirm`), several choices `choice_popup`, a popup of your own that must act once `decide_once`
- a profile's programs `db.programs` (`ProgramStore`), what Start runs `ProgramSettings`, a name none has yet `programs.free_name`
- a program drawn `widgets.program_graphic.ProgramGraphic`
- whether a formula can run `custom_formula.compile_formula`
- a JSON setting the user made by hand, read past its damage `storage.damaged.read` / `readable`
- a saved session's formula lines `formula_slots.session_formulas`
- a saved session's program `session_program.recorded_plan`
- a saved formula into a slot `FormulaSettings.assign_saved`
- message `popups.info_popup` (`ctx.info`), one with rows of its own `make_message_popup`, the one after a Restore `backup_flow.restored_popup`
- an action that needs a profile, tapped with none `profiles.ask_for_profile(action)`
- list popup `make_scroll_popup`, one to pick from `pick_one_popup`, a number to set `value_popup`, a file chooser's `file_dialog`, any popup's buttons `button_row`, a phone's dialog kept above the keyboard `above_keyboard`, a popup's and an in-screen card's
- a sound's picker `open_sound_picker`, its file `open_audio_file_chooser`
- Cancel/Close `cancel_button()`, an action beside the prominent one `neutral_button()`, a minor one `text_button()`, a destructive one `danger_button()`, a row's delete `delete_button()`, a rename's pencil `rename_button()`
- a table's cell `table.table_cell`
- toast `_toast` (`ctx.toast`), with Undo for what a delete took `ctx.toast(message, undo=...)`
- modal surface `paint_panel`, outline `theme.outline`
- screen background `fill_background`
- fold button `folds.FoldChevron`, the chevron of a row that opens a page `rows.row_chevron`, such a row among Settings' folds `ThemedAccordion.add_link`, a group's heading over them `ThemedAccordion.add_group`
- a switch between views `widgets.choice_toggle.ChoiceToggle`, an option's switch or a radio `checkbox_row`
- a long list's jump to its top or end `widgets.scroll_jump.ScrollJump`
- a scrolled page whose content changes `widgets.scroll_jump.StableScrollView`
- a screen's top row with the profile's badge `profile_badge.top_row` / `title_row`; a Settings section opened from another screen `_AccordionSection.open_at_top`
- a setting's name over a control that holds only its choices `settings_sections.common.setting_heading`
- text of any length `theme.wrapped_label`; label height `fit_height_to_text`, a layout's `fit_height_to_children`, a message set later `message_label`, text placed in its box `text_fills_box`, wrapped at its width `text_wraps_at_width`
- label width `fit_width_to_text`, text cut to a width `theme.fit_to_width`, one line of a row `theme.one_line_label`
- row height `fit_row_to_text`
- text width `theme.text_width`, height `text_height`
- count with its noun `formatting.format_count`, a length as it is set `formatting.format_length`
- a colour that must read on a surface `theme.with_contrast`
- inline rename `rows.RenameRow`, a whole number with − and + `rows.NumberRow`
- a row or card tapped as a whole, holding several texts or a drawing `styled_button.RowButton`; any other widget made tappable `styled_button.PressBehavior`, never Kivy's `ButtonBehavior`, which acts once per finger; the option in use among several side by side `StyledButton.chosen`
- one action for several fingers, in a widget that handles its own touches `touch_utils.down_together`, one that acts on the press `touch_utils.part_of_press` ([ui-theme](ui-theme.md#widgets))
- a list whose rows a finger slides aside off a button `history_sections/swipe_rows.py` `SwipeListView`, `SwipeRow` ([history](history.md#swiping-a-row))
- a session's stats rows `rows.StatRows`
- debounced change `UserSettings.after_settle`
- session titles and stats lines `app/ui/session_labels.py`
- a built-in metric's name `series_names.BUILT_IN_NAMES`, a mind state `mind_state.MindState`
- scoring `scoring.GoalAccrual`
- a one-shot sound `OneShot` (the engine's slots), a built-in sound's file `KeptSounds.path`
- graph glyphs `GraphSet.wire_glyphs`
- headset names `Headset.name()` / `device_labels.py`, its label and status line `Headset.show_selected`
- a profile's headset `Headset.load` / `Headset.scan`, the paired devices `Headset.find_paired`
- the Android check `android_jni.on_android()`, the app's Activity `android_jni.activity()`
- legends `LegendBar`
- a graph's y axis `graph_scale` (`LinearAxis`, `CentredAxis`, `LogAxis`), a number too long for an axis `formatting.format_compact`
- a tip on a Session screen's control: a `Tip` in `tips.py`, its bubble `widgets.tip.TipBubble`; a topic of the help `HelpScreen.open(opened_from, topic)`
- an exported file's name `AppContext.file_name(what, when, ext)` (`storage.file_names`), a name not yet taken `free_name` / `free_path`
- file copy `copy_file_atomic`, a file the app writes `write_file_atomic`, a file exported to Documents `android_share.move_to_documents`, one sent to another app `android_share.send_to_app`, a file name the user typed `file_names.typed_name`
- sessions out of the app `ShareFlow`, a session as a file `session_file.session_file`
- temp removal `discard_file`
- in tests, a timer's or glide's wait `KIVY_CLOCK.advance` / `run`, a layout's `settle()`, what a theme change must reach `on_window`, the app `fresh_app` (the run's one, on a new profile) or `build_app(seed)` (its own), a flow on `stub_context()`, a session by `tests/_app.py`'s helpers, on its real runner `fast_ticks`, every screen `check_views`, every popup `tests/_popups.py`;
  Android's Java classes and its Bluetooth question `tests/_android.py`:
  never `__new__` → [app-platform](app-platform.md#tests).
