# Session screen, Settings, first run

The live Session screen, the Settings screen and the first run.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Session screen

- **Session screen** (`live_session.py`): its parts in `session_sections/`, built by the screen and reached as its attributes, and a warning over the graph:
  a low headset battery, mains noise, or why a check ended the session (`show_alert`) lies on a panel over the top of the graph, a finger's room under the view switch, and moves nothing: a line in the page's flow pushed the graph down mid-session;
  a tap puts it away (it covers the graph's buttons), and the next warning or the next start decides again;
  `header` (`SessionHeader`: the headset, the clock, the state or the Shamatha pill, and the profile's badge;
  as tall as the badge's touch box, or the headset's name or the tallest state name at the state's width where that, with 4 dp over and under it, is taller (`_fit_height`), so a state change mid-session never moves the page;
  the page has no margin above it, as the badge's circle is drawn 8 dp in from its touch box),
  `graphs` (`LiveGraphs`: Metrics, the metrics graph and its legend, or EEG signal, the waveform, the band power and its legend, behind their switch, inline, no separate screen;
  the view shown is the one in its area, and only its graphs draw; the training mark, the raw feed, the mirror reload, `on_lines_shown`),
  `stats` (`StatsStrip`), `controls` (`ControlBar`, a hook per tap; `picker`, its `StartPicker`, [programs](programs.md#the-picker-beside-start)),
  `end_card` (`EndCard`, the session-end card with quick notes) and `connect_overlay` (`ConnectOverlay`: the `LoadingOverlay` with Cancel, and once the connection failed Retry, with Try a demo session when no headset was found).
  The screen keeps what spans them: the training mark (`set_training_series`: legend and stats strip), the start time (header and graph) and `clear_readout`.
  The header's headset label (`HeadsetLabel`) draws a marker before the name, in the label's left padding, the name left-aligned after it: a grey ring not connected, an amber ring connecting, a green dot connected, a red dot recording.
  The headset's and the state's names wrap in their thirds of the header, which grows to the taller of them and the badge.
  The link comes from `Headset.show_selected`, recording from the session's `Connected`, `Paused`, `Resumed` and the teardown (`set_recording`); ring or dot tells the link without its colour, and the colour is the role's `with_contrast` on `C.BG`, repainted on a theme switch.
  A ring is a disc with a hole in the screen's colour, a dot the same hole in its own colour: Kivy keeps drawing an `Ellipse` resized to 0 in its last shape.
  `end_card.show(sid, stats, title=)` fills the card: Duration, the `session_score_rows` rows, Time above threshold and Longest streak, 22 dp lines with no gap (`_set_rows`: `rows.StatRows`, the session detail's too, attaches as many pooled rows as the session has).
  `_arrange` lays it out by the card's width, re-run on every width change, so a phone turned with the card open re-flows it with the typed notes kept:
  from 520 dp inside the card (a landscape phone, ~670) two columns, the stats left and the notes field right, as tall as they are;
  else one column, the stats over the notes field, two lines of its text and its padding tall (`_notes_h`, `ThemedTextInput.lines_tall`, re-read when its line height changes);
  Delete and OK under both.
  The title follows the arrangement by the same rule, `_in_two_columns`, applied to its own width, which spans the card's inside (`_fit_title`, so it can't depend on which of the two width changes Kivy dispatches first):
  `Session saved · <session_title>` on one line over two columns, the name on a line of its own under `Session saved` over one, either cut with an ellipsis to its line (`_cut_to_width`), never wrapped further.
  `ControlBar` holds only the buttons the session's state takes, attached or not, never greyed: `show_idle` Start and the duration, `show_running` Pause, Stop and Mark, `show_paused` Resume and Stop.
  The running ones come with the session (`Connected`): while a Start scans or connects, the idle ones stay behind the connecting card, which takes every tap.
  `SessionControls.start` ignores a Start while a session runs or connects; during the scan a second one takes the first one's place.
  One is filled in each state, Start or Stop; Stop isn't red, since it saves the session and red is for what destroys.
  The buttons take each other's places, so a tap that began before they changed, or within a double tap's time after (`DOUBLE_TAP_S`), presses none of the new ones:
  the second tap of a double tap on Start would pause the session it started, or ask to stop it;
  and the page's ScrollView hands a quick tap down only as the finger lifts, so one on Pause as the timer ends the session would press Start, through the end card.
  A button that left the bar under a held finger reports nothing either (`_report`).
  Adaptive landscape layout: `_graph_height` gives the graph what the page leaves it under the stats and the controls when that is at least `dp(300)` (the desktop's default 800x600 window, the tabs under it, leaves 309 at the largest text size), else the viewport's height, the page scrolling (never under `dp(240)`).
  The bottom bar lives inside the body ScrollView.
- **The Session screen shows one profile's session.**
  `ShownSession` (`app/ui/shown_session.py`, the app's `_shown`) is that session: its `owner` is the profile whose session the screen shows (graphs, readout, end card), set at Start (`take`), cleared when the start never became a session (a Cancel, a wait's give-up) (the Start already emptied the display).
  It holds the graphs' `mirror` (`LiveMirror`, which the tick records into and the graphs reload from), and the end card's notes and delete go through the history flow (`HistoryFlow.save_notes`, `delete_sessions`).
  `drop` takes it off the screen:
  the end card, if open, closes through `close` (notes saved unless the session is gone, bell stopped; the one way every card closes, OK included);
  then `clear` empties the graphs, their mirrors and the readout (`LiveSessionScreen.clear_readout`: what a fresh screen shows, through the header's and the stats strip's `clear`).
  It runs when another profile is picked (`_activate_user`), when that profile is deleted, and when History deletes the shown session (`RunningSession.recorder.session_id`, kept after the stop).
  Re-picking the shown profile resets nothing (`Profiles.on_switch` allows that mid-session, and a reset there would wipe the running session's graph).
  An idle threshold change (#83) clears the display but keeps the owner, so a later switch still closes an open card.
  A threshold put in force reaches the graph's line and the stats bar's Target together (`ShownSession.show_threshold`).
  The stats bar shows the `LiveScore` each tick hands it (`stats.update`), refreshed once more at the session's end and on resume (ticks are skipped while locked), and `stats.set_mode` redraws it when a profile's Live/Avg choice loads.
- Stats bar (#113): three slots on the metric the session is scored on, the end card's numbers as they build up.
  Live: the scored value, the Target it is scored against (the threshold, or a program segment's target) and the current Streak; Avg: the Average, the time On target and the Best streak.
  The Avg titles are History's period-totals words, which fit a third of a 360 dp phone at the largest size where the end card's "Time above threshold" and "Longest streak" don't.
  The first Live title is the name on the graph of the series the legend marks `»` (`set_training_series`, which redraws the bar through `stats.set_scored`); it stays after the session ends until `clear_readout`, and reads "Score" before any.
  A program's segments are scored on different metrics, so its Avg average is the running segment's ("Segment avg"); the time above and the streaks are the whole session's, as on the end card.
  The bar reads `SessionManager.live_score()`, running totals, not `compute_statistics`, which walks every tick and runs only at a checkpoint or the save.
  Live / Avg is a `ChoiceToggle` (both positions shown, the chosen one filled); the choice persists per profile as the `stats_view_mode` setting.
  **Target** is a control in Live (rule 17 of [ui-design](ui-design.md)), a dropdown sign after its value: a tap (`on_target` → `SessionControls.pick_target`) opens the threshold's quick picks and slider (`popups.value_popup`).
  With no session it shows the next Start's target.
  A program sets its own: while one runs the tap is refused as Settings' controls are, and with one loaded it says where its targets are ([metrics-scoring](metrics-scoring.md#scoring)).
  Values are `F.capped(F.H2)` so "59m 59s" keeps to its third; only the first title, a metric's name, wraps in its slot.
  The bar is as tall as two lines of that title over its value at any text size (`_fit_height`; 48 dp at Normal, the touch floor of Live / Avg), whatever the name is now, so another metric moves nothing.
  `test_the_stats_bars_titles_and_values_keep_to_their_thirds` checks every other title and every value at the largest size, and `test_the_stats_bars_first_title_shows_every_metrics_name_whole` every built-in metric's name, at 1 and at 2.75 px per dp.
- **The on-target sign** (issue #13, #186): while the metric the session is scored on holds at/above the tick's target (`scoring.on_target`, as the time above and the streaks count it; debounced over 3 ticks each way, `shamatha_transition`) the header status label becomes a bold sign on a green `C.SHAMATHA` rounded pill:
  "Shamatha" when that metric is the shamatha score, else "On target" (`header.set_scored`, from each tick's `score_key`), since "Shamatha" would name a state the session didn't measure;
  otherwise it shows the classified state.
  A pause puts it out (the run's debounce state too) and the status reads "Paused", so a resume shows the last tick's state ("Running" before the first) and lights the sign only after its 3 ticks;
  a tick scored on another metric than the last (a program's next segment, `SessionRun.sign_key`) starts the crossing anew, and an unlock names the sign for the metric its locked ticks were scored on.
  The pill is a `Color`+`RoundedRectangle` in the header's `_state_label.canvas.before` sized to the text (`_position_shamatha_chip`, bound to the label's `texture_size`).
  `header.set_shamatha(active)` toggles its alpha and the text/`readable_fg(C.SHAMATHA)` colour; `update_state` records `_last_state` but skips restyling while the chip is active, so the tick stream can't overwrite it.
  Crossing is detected by the pure `scoring.shamatha_transition(active, above, streak, enter_ticks=3, exit_ticks=3)` on the session's runner (debounced: 3 ticks / 1.5 s each way against 2 Hz noise);
  only the *change* is dispatched to `set_shamatha`.
  Reset at session start/stop and re-synced on Android resume.
  The pill's `Color` is a plain instruction, painted only by `_paint_shamatha` (a `C.add_listener`), its alpha the on/off toggle: a light theme draws `C.SHAMATHA` darker, with light text on it, so a switch while it is lit repaints both.

## Tips

- **Tips** (`app/ui/tips.py` `Tips`, the app's `_tips`) teach on the control at the moment it is used, in place of a wizard to read first.
  In order: Start, before the first session; the target's line on the live graph, in it; the strip's Target and the picker beside Start, between sessions.
  One shows at a time, the first left whose time it is, so one that was let be holds back none after it.
  One that follows a closed one waits for a session's start or its end, so they never come in a row.
  Both come from the session's events (`Tips.on_session`), which arrive after a screen lock too: a session that ran under one is over by the next frame.
  A tip is done when it is closed (Got it) or its control was used, even before the tip came; then never again: the profile keeps the done ones' keys (`tips_done`).
  More opens the help's topic on it, and Back returns; the graph's tip has none, as it shows mid-session.
  The Target's and the picker's come only once the profile has a session behind it, and one that has needs no Start tip.
  A profile that has sessions and nothing stored (it is older than the tips) starts with the first session's two done.
- What a tip waits for is asked every frame while the profile has any left (`_follow`), as its target moves with the page, the threshold and the layout; with none left nothing runs.
  Nothing laid over the page shares the screen with a tip (`LiveSessionScreen.uncovered`: the end card, the connecting card, a warning).
- `TipBubble` (`app/ui/widgets/tip.py`) is the bubble: the theme's text colour for its fill, so it reads as laid over the screen, its tail on the target, over it where there is room and under it else (`bubble_place`).
  `TipLayer` keeps it at its target right over the page, and takes it off the screen while the target is scrolled out of view or off the page (another view, a fullscreen graph).
  The demo video's bubbles are the same widget ([VIDEO](../../tools/VIDEO.md)).

## Help

- **The help** (`app/ui/help_screen.py` `HelpScreen`) is a list of topics, each opening its own page; only the page shown is built, the list's rows once.
  Back goes from a topic to the list, where it was scrolled to, and from the list to the screen the help was opened from; a topic a tip opened goes straight back to the session.
- Its texts are `app/assets/help/help_<lang>.txt`, read by `help_texts.load_help_topics`: `## [key] Title`, then one line per paragraph or list item, never broken by hand, since it wraps at the screen's width at any text size.
  The key is what a tip opens a topic by, the same in both files (`tests/test_help.py`).
  A list item (`- `, `1. `) hangs its text beside its mark (`text_block`).
- It is in the user's language (`help_language()`: Android's locale, or on desktop `LANGUAGE`'s list and then `LC_ALL`/`LC_MESSAGES`/`LANG`; the first language with a help file, else English; Windows and macOS builds usually set none of these).

## Settings screen

- **Settings screen** (`settings_screen.py`): its title and the profile's badge (`profile_badge.title_row`, pinned above the folds), then `ThemedAccordion` sections:
  Practice (Threshold and metric, max 180; **Programs**; Audio; Custom formulas), Headset (Device), Appearance (Display), Profile and data (User profile; Data backup), Help; where a new one goes is rule 17 of [ui-design](ui-design.md).
  A group is its heading (`ThemedAccordion.add_group`, a label that takes no tap) and the rows added after it; every group has one, those of one section too: without it such a section reads as part of the group above.
  No section is open until the user opens one, and it stays open while the app runs; one reached from another screen (Programs from the picker beside Start, Device when Start finds several headsets, User profile from the badge) opens at the top of the page (`open_at_top`).
  Help's row, Help & troubleshooting, opens a screen of its own (`ThemedAccordion.add_link`, [below](#help)).
  Developer tools (crash triggers) is there only in a debug build (`android_jni.debug_build`): an APK a developer can attach to, or a desktop run from the source.
  Every fold is its own class in `settings_sections/`, built into its accordion section, reporting the user's actions through its hooks and reached as an attribute of the screen:
  `.profile` `ProfileSection`, `.device` `DeviceSection`, `.backup` `BackupSection`, `.audio` `AudioSection`, `.display` `DisplaySection`, `.formulas` `FormulaSection`, `.theme` `ThemeSection`, and the Developer tools section;
  the Threshold and metric fold holds two, `.threshold` `ThresholdSlider` (the slider, its steps and presets, its lock while a program runs) and `.metric` `MetricPicker` (the sound's metric), because two owners use them: the threshold the session's controls and Start, the metric `AudioMetric`;
  so does the Audio fold, `.audio` and `.timer_sound` `TimerSound` (the session end sound and its Test), and the Display fold, `.theme` at its top and `.display`; `.programs` is `ProgramsSection`.
  The screen keeps only the fold order and its on-enter refresh; each part of the app is given the section it owns (`Profiles` the profile section, `BackupFlow` the backup one, `AudioMetric` the picker), as `Headset` is given the device one.
  Its scroll view sits in a `ScrollJump` ([ui-theme](ui-theme.md)): while it scrolls, a round arrow button over its bottom centre jumps to its top or its end.
  The metric picker keeps no copy of the choice: it reads its radios and slot buttons, and the profile's setting is the one owner.
  Audio's feedback and reward pickers are one `SourcePicker` each (a `SourceSpec`: label, title, choices, default), and its alert toggles are a table by setting key with one hook (`on_alert_toggle(key, on)`).
  What more than one section builds with is in `settings_sections/common.py`.
  User profile uses the shared `UserPickerForm`; Data backup has Backup and a Restore that looks destructive (`danger_button`), under a note on what a backup leaves out.
  Rotate screen and Marker hotkey, in Display, are built on a desktop only: a phone turns its screen itself, and a tap on its graph sets a marker.
  Graph series are picked on the graph (the series picker); `graph_series.FIRST_RUN_LIVE_SERIES` is only the first-run default set.
  Custom formulas has **three named slots** (Formula 1/2/3, named Custom 1–3 by default), one `FormulaSlot` each (`FormulaSection.slots`): name input, expression input, Apply, Save, and per-slot status.
  In Threshold and metric, a `[1][2][3]` button group below the "Custom formula" radio selects which slot drives the audio (`MetricPicker.on_formula_index` → `AudioMetric.on_formula_index`).
  **Programs** lists the profile's programs, each opening its page ([programs](programs.md#settings--programs-and-a-programs-page)); which one Start runs, and a timer's length, are picked beside Start only.
- **Locked-screen sessions** (Settings → Device, Android):
  whether battery optimisation applies to the app and the buttons that open the phone's settings, from `PowerExemption.refresh` ([app-platform](app-platform.md#background-running-android)).
  `DeviceSection.show_power_state` attaches the row, so off Android it never shows; a row with nothing to open has no button row.
- **Device list** (Settings → Device): one row per paired device, `device_row_text(alias or Bluetooth name, address)` (`app/ui/device_labels.py`): every MindWave advertises the same name, so the address tells rows apart.
  - **Marks:** the selected headset's row has the `SELECTED` fill and the connected one the Bluetooth glyph (`DeviceSection.mark_bt_devices`).
    The screen reads them from `Headset.state()` (`app/ui/headset.py`, the app's `_headset`) whenever it shows device status:
    a list populate, `update_device_status`, and `on_pre_enter`, since the link can drop between sessions with nothing on screen.
    Every row is built with the glyph so its slot exists (`StyledButton` makes an icon label only at construction) and `set_icon("")` blanks it.
  - **Names:** the pencil opens the inline editor a session's rename uses (`rows.RenameRow`, stopping at `MAX_DEVICE_ALIAS` while typing) under the row;
    a list that lands while it is open (scans run off the main thread) keeps it, with its text, under that headset's new row;
    Save or Enter calls `Headset.on_rename(address, bluetooth_name, text)`, which stores the alias and relabels the row (`relabel_bt_device`);
    for the headset in use it also relabels the status line and the Session screen's label (`Headset.show_selected`, which a pick in the list goes through too).
    Aliases are app-wide, not per profile: `bt_device_aliases`, a JSON `{address: alias}` in `app_settings` (`DatabaseManager.get_headset_names`, which reads past a damaged name), because a headset is the same object whichever profile uses it;
    the selected headset stays per profile (`bt_device_address`).
    Blank, or the Bluetooth name itself, drops an alias, and one is cut to `MAX_DEVICE_ALIAS` (24) characters to keep its row on one line.
  - Everything that names the selected headset (status line, the Session screen's label, the connect overlays, session names) goes through `Headset.name()`.
    A session's name is taken at its first checkpoint, so a later alias doesn't rename it.

## First run

- **First run is the user gate's popup** (`ProfileGate`, see [app-platform](app-platform.md#user-gate-and-profiles)): a `UserPickerForm` to create a profile or pick an existing one (e.g. after a restore) without retyping the name.
  It is a Popup, not a Screen, because a TextInput inside a Screen doesn't get keyboard focus on some Android devices.
  A new profile (`ProfileGate.complete_first_run`) and a picked one without a headset (`ProfileGate.pick_existing`) are scanned for by their load: a single paired MindWave is selected, and with several Start asks which;
  before Android has allowed Bluetooth a new one gets a card that says why Android will ask instead (`Headset.explain_bluetooth`, [eeg-bluetooth](eeg-bluetooth.md#connection)).
  Both leave through `ProfileGate._finish_first_run` for the Session screen.
