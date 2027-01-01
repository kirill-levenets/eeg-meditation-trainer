# Session detail (diary)

The session detail opened from History, a session's or a set's (#162): stats, notes, graphs, the what-if threshold panel (#50) and the band breakdown.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Detail screen

- **Diary detail** (`diary_screen.py`): session stats, notes, labels and mood, graph tabs (Metrics, EEG signal, Band power).
  Its parts are sections in `app/ui/detail_sections/`, each built into the detail's page by the screen and reached as its attribute:
  `.stats` (the stats grid's `rows.StatRows`), `.bands` `BandSection`, `.notes` `SessionNotes`, `.graphs` `DetailGraphs` (with `detail_graph_data`); the what-if panel is `.what_if`.
  Each part keeps its own loading state;
  the screen keeps the order (the stats, the graphs right under them, the what-if, Time at levels, Band power, the notes, Share and Delete), the title with its rename, Delete, Back and the what-if's wiring, and `SessionDetailFlow` fills the parts.
  **Labels** (#161) are `.labels`, a `LabelChips` (`detail_sections/label_chips.py`, a `StackLayout` that wraps) placed by `SessionNotes` between the notes and the mood:
  a chip per label the session carries, from the row History gave it (`session["labels"]`), then a tinted "+ Label" (`tonal`); each chip is cut to the row's width (`fit_to_width`) and they are laid out again at a width or text size change.
  Any chip fires `on_edit`, which the app wires to `LabelsFlow.label_session(session_id)`: the label list for that one session, where a change is written at once, so the labels are not part of the notes' snapshot.
  Opened from History (`show_session(session)`, a set's `show_set`, [below](#set-detail)) or from its set's detail, with a back button and the profile's badge in its top row (`profile_badge.top_row`), titled by `session_title` (wrapped where it is longer than the screen is wide).
  **Rename** is the pencil beside the title, which opens the shared `rows.RenameRow` under it with the name less its start time; a save goes through `on_rename_session` or a set's `on_rename_set`, History's list with it.
  **Delete session** (**Delete set**), low-emphasis on a row of its own under Share, asks through History's confirmations (`SessionDetailFlow.confirm_delete` → `HistoryScreen.confirm_delete` / `confirm_delete_set`);
  once the session is gone `_deleted` drops the edits typed for it (`notes.forget`) and goes back.
  **Share session** (**Share set**) saves the notes first (`notes.flush`), so the file has what the page shows, and hands on to `ShareFlow` ([below](#sharing)); the button says of what, since Band power's table has a Share column.
  Its stats grid (`StatRows.show`, as the end card's; its lines grow with the text size, the end card's keep theirs so the card stays within the screen) is Duration, the `session_score_rows` rows, Time above threshold, Longest streak and Mood;
  the one average it shows is the scored metric's (Average Shamatha for a session that saved no metric).
  The average Meditation and Shamatha and the time Shamatha was 90 or more aren't on the cards but are still stored; the calendar uses the average Shamatha.
  **Notes are never lost** (#40):
  no Save button: `SessionNotes.show` snapshots the fields as shown, and `on_pre_leave` → `notes.flush()` saves the fields that differ.
  Back, a bottom-nav tab and Android back are all screen changes, so one hook covers them.
  `_flush_on_leave` (on_pause / on_stop) flushes the detail only while it is the current screen: leaving already tried, and a retry on every pause would repeat a failed save's error (e.g. for a session deleted since).
  Leaving sends only the changed fields.
  **Mood** is a `MoodSlider` from "1 low" to "5 high"; an unrated session (0) reads "Not rated", in the stats grid too (`session_labels.mood_text`), and its slider shows no knob until a touch rates it, wherever it lands, so leaving can't rate it.
  A successful save moves the snapshot; a failed one stays pending and is retried on leave.
  Per-session formula series are **replayed**: the load worker (`_load_detail`) runs `compute_session_formulas`,
  which rebuilds the evaluators from `formula_slots.session_formulas(session)` and recomputes their series via `recompute_formula_series` over the rows it already read.
  Those are the session's recorded `custom_formulas` (the Settings slots, `recorded_formulas`) and, for a program session, its program's formulas (`recorded_plan`).
  A program's formula lines are named `"Program: <name>"`, as the Session screen named them while it ran (`program_line_name`).
  `recorded_plan` is None for a record that can't be read, and a formula of the wrong type in one runs as a formula that doesn't compile ([programs](programs.md)), so no record stops the open.
  Formula series aren't stored per tick:
  `detail_graph_data(rows, series)` takes them from the replay (a slot the session didn't record stays empty), and the metrics graph's fill step calls `DetailGraphs.set_formula_names(names)` first, which names the series.
  A program session shows exactly its program's lines, as the Session screen did while it ran: the open calls `DetailGraphs.show_program_lines(recorded_plan(...))`, which runs the live graph's `show_program_series`.
  While it does, the picker lists those lines and `GraphSeries.persist` saves nothing (the graph's `program_keys`, as a running program's on the live graph), so the profile's History selection is never overwritten;
  every simple session opens with that selection (`apply_saved`), which costs nothing when it already shows: `set_visible` changes and redraws only what differs.
  So a program session draws as it did live: each segment's line, a program formula's too, in the gradient over its segment by the stored ticks' `score_key` ([graphs](graphs.md)).
  **Try another threshold** (#50, the what-if):
  `WhatIfPanel` (`app/ui/widgets/what_if.py`) under the stats grid: threshold controls (a slider, ±5) and Reset over the time above threshold and longest streak at them, view only;
  one control for a simple session, one per segment for a program.
  The engine is `app/session/what_if.py`:
  `scored_ticks(session, rows, formula_series)` gives each tick's value and recorded target and the `Segment`s the controls move.
  A simple session has one segment over every tick, its values from the stored per-tick record (#83) when every row has one;
  else from its saved metric (its stored column, or the formula replay's series for a formula slot; meditation for a session from before #51, which is what its recorded numbers were measured on) at `threshold_used`.
  A program has one segment per program segment, each with the metric the session ran it on, its target as the live session reads it (`segment_target`: a whole number, 50 when missing or unreadable
  — the graph's steps, the live goal and the start's threshold use it too) and, when it scored a custom formula's line, that formula's `name`; a segment the session never reached is dropped.
  The metric is `runnable_plan`'s, Shamatha for a formula that doesn't compile, unless the session is from an older build that scored such a formula on its own line (read as 0):
  then it is `planned_keys`, read when the record shows that line or there is no record, and a session without one then can't be replayed, as its formula has no series.
  A segment starts where the per-tick record shows the live session switching to its metric and target, searched from the last switch found:
  the live session switches on elapsed time and the session's runner drops an overrun tick, so the switch drifts off minutes x 2.
  A segment like the one before it can't be told apart, so it starts its minutes after it, capped at the next switch found;
  a segment left with no tick is dropped, and the rest keep their program `index`, which numbers their titles.
  Without a record a segment starts by its minutes, as the graph's steps do (`SessionProgram.threshold_steps(2)`), never by the row timestamp, which is the EEG stream's clock.
  Values come from the per-tick record, else from the stored columns and the program's formula lines the graph's replay already computed over the whole session (`formula_series`, so each formula runs once):
  every released build evaluates a program's formulas on every tick from the start.
  `scored_ticks` returns None when it can't be replayed: a formula the replay couldn't rebuild (formula series aren't stored per tick), a program that can't be read or has no tick.
  `rescore(ticks, overrides)` re-runs the live accrual (`GoalAccrual`) with each segment's ticks against its override, or with None against their own recorded targets;
  so as recorded it gives back the recorded numbers by construction (known-answer tests against the real `SessionManager`).
  The whole session's streak carries across a segment boundary, a segment's stays within it;
  `per_segment=False` skips the segments' own stats (a simple session's recompute: ~1 ms for 3 h on desktop).
  `line_steps(ticks, overrides)` is the graph's line: each moved segment's value from its start, an untouched one's recorded steps clipped to it.
  The panel starts as recorded and a moved control applies its threshold to every tick of its segment; recomputes are coalesced to one per frame (`Clock.create_trigger`).
  A program's segments are titled `<n> · <metric> · recorded <target>` (`DiaryScreen.set_what_if`: n from the segment's `index`, the name through `SERIES_NAMES`) and show their own `Above · Streak`;
  the totals under them are titled `Whole session` (attached for a program only).
  The load worker builds the ticks in their own guarded step after the graph data, so a row it can't score fails only the panel and Time at levels, which say the session can't be replayed, not the graphs;
  the panel's fill step runs last, so it can keep the metrics graph's recorded line (`threshold_steps`, a read accessor), which Reset puts back.
  A slider's range covers its segment's values and recorded targets (a formula can go below 0 or past 180); the graph draws a threshold outside its 0–scale range on its floor or ceiling, as it draws such values.
  A session it can't rescore gets a message in place of the controls ("This session can't be replayed."), as do the open ("Loading…") and a failed load;
  the line under the title ("Recorded at <targets> · nothing is saved", or for a program "Each segment starts at its recorded target · nothing is saved") goes with the controls; it and the segments' lines wrap at the screen's width.
  Reset, in the always-attached header, is enabled only while a control is moved;
  every message state clears the session from the panel (and its segment controls: a late value from one is ignored) and disables it, so Reset while the next session loads can't put the last one's line on its graph.
  The chevron right after the title (`_btn_collapse`, History's `folds.FoldChevron`) folds the body away, detached, with Reset left in the header:
  whichever of the controls or the message it shows comes back on unfold, and a session or message set while folded stays folded.
  It is saved per profile as the registry setting `what_if_collapsed` (`DiaryScreen.what_if` exposes the panel).

- **Only the shown tab's graph draws**:
  `DetailGraphs.show_tab` enables drawing on the shown graph and pauses the others (`set_drawing_enabled`; enabling redraws), as the live screen's `LiveGraphs.show_view` does for its hidden view
  — so a fit, a data load or a theme switch costs nothing on the hidden tabs.
  The three tabs are one zoom group (see [graphs](graphs.md)).

## Set detail

- **A set's detail** (#162) is the same screen: `SessionDetailFlow.on_set_select(set_id)` opens it from the set's History row (`HistoryScreen.session_set`, the set as History lists it) and `DiaryScreen.show_set` fills it at once;
  the worker `_load_detail(token, members)` loads it as it loads a session, which is a set of one.
  Its title is its name, else `<start> - N sessions` (`session_labels.set_title`: the default is derived, never stored).
  Its stats are Duration (the sum), Sessions, `set_score_rows`, Time above threshold (the sum) and Longest streak (its sessions' longest); a set has no mood, notes or labels of its own.
  `set_score_rows` gives the shared metric and its length-weighted average (`SessionSet.score`), "Mixed" for sessions scored on different metrics (a formula is told by its recorded text as parsed, whatever its spaces and brackets, and a program by its name: `session_set._trained`), "Per segment" for program sessions;
  Threshold is the one all its sessions ran at, else "Per session".
  Band power ("whole set") sums its sessions' band totals; Time at levels counts all their ticks.
  In the notes' place, "Sessions in this set" (`detail_sections/members.py` `SetMembers`): a row per session, its title and stats line, which opens its detail (`SessionDetailFlow.open_member`), and Remove, which asks first and takes it out of the set (`SetsFlow.confirm_remove`), never deletes it.
  Back from a session opened there opens the set again where it was scrolled (`show_set(session_set, scrolled)`); every other open starts at its title (`scroll_jump.rest_at`).
  Ungroup the set stands beside Share set (`SetsFlow.confirm_ungroup`).
  After any change of the sets the set on screen shows itself as it now is, where it was scrolled, or once it is gone the detail goes back (`SessionDetailFlow.sets_changed`).
- **Its graphs** are its sessions' rows end to end (`detail_graph_data(rows, formula_series, joins)`), each join a dashed vertical line (`ScrollableGraphWidget.set_joins`);
  a graph holds as many points as the set has (`set_capacity(max(GRAPH_POINTS_MAX, points))`), so a set past 3 h is drawn whole.
  A formula line shows only when every session recorded the same formula in its slot (`session_set.shared_formula_series`); no program is applied, so a program's own lines don't show.
  When the rows carry no per-tick record, the scored line's gradient and the threshold's steps come from the joined ticks (`steps_from_ticks`), so each session draws its own metric and target;
  an older program session without a record gets its gradient per segment the same way.
- **Its what-if** has a control per session, or per segment of a program session, over the sessions' ticks end to end (`what_if.join_ticks`, each `Segment` marked with its session's `member`):
  titled `<n> · <time> · <metric> · recorded <target>` (`<n>.<k>` for a program's segment; `session_labels.what_if_text`), under "Each session starts at its recorded target · nothing is saved" and over totals titled `Whole set`.
  `rescore` resets the streak at a join, so no streak runs from one session into the next.
  If any of its sessions can't be replayed, `join_ticks` is None and the panel says `NOT_REPLAYABLE`.
- **Share set** gives a ZIP with a file per session, named by its first session's start ([sharing](#sharing)).

## Sharing

- **One file is one session** (#201), whether it is shared from its page, its set's or History's selection: a session is its CSV, several are a ZIP with one each.
  `ShareFlow` (`app/ui/share_flow.py`, the app's `_share`) is all of Share: `share_session(id)`, `share_set(ids)` and `share_selected(ids, done)` suggest the name and open the one dialog, and `_share` carries the choice out.
- **The dialog** (`share_dialog.open_share_dialog(title, file_name, on_choice)`) asks the file's name and whether the notes, mood and labels go with it (on each time: nothing remembers it off), and answers with a `ShareChoice`.
  A typed name is made safe for a file and gets its ending (`file_names.typed_name`, the desktop backup's too): "sit 12/10" is saved as "sit 12_10.csv".
  On Android it ends in **Send…** and **Save**, and says that the file is kept in Documents either way; on a computer it has the folder and **Save**, since there is no share sheet to open.
- **The file** (`session_file.session_file`, Kivy-free) is plain CSV, with no plan behind it but to be readable by a person, a spreadsheet and a script:
  ten `name,value` rows named as the session's page names them (Profile, Date, Name, Demo: Yes or No, Duration, Metric trained, Threshold, Mood, Labels, Notes), an empty line, then the ticks under their header.
  - The rows are always the same ten in the same order, an unknown or left out one empty, and a line break inside a text becomes a space, so a script skips eleven lines.
  - Metric trained is empty for a session from before #51, which saved none (`scoring.recorded_score`).
    Threshold is every target in order, not the card's cut line; a program's lists its segments, each with its length, the metric its ticks were scored on (`what_if.program_keys`, the what-if's own) and its target (`session_labels.session_threshold`).
  - Each formula the session recorded has a column under its name, replayed as the page's graphs replay it (`formula_slots.session_formulas` → `recompute_formula_series`):
    on evaluators of the file's own, so it neither feeds nor reads the running session's `avg()` windows.
    A name a stored column or another formula has gets a number, and `score_key` holds the column's name, so it names a column of the same file; a formula that can't be replayed has none.
  - The database's row numbers (`id`, `session_id`) are left out.
  - It starts with the UTF-8 marker, without which Excel reads Cyrillic as the system's 8-bit alphabet.
  - A text that starts with `=`, `+`, `-` or `@` gets an apostrophe before it: a spreadsheet would run it as a formula, and the file may come from someone else.
- **Writing** runs off the main thread behind the overlay, straight into the file (`write_file_atomic`), and a ZIP one session at a time (`sessions_zip.write_sessions_zip`), so a long selection is never in memory whole.
  On a computer it goes into the folder picked; on Android into the app's `exports` folder and on to `Documents/EEGMeditation/` ([storage](storage.md#exports-to-shared-storage)).
  A copy to Documents that failed keeps the file there, and the popup says where.
  A session with no tick has no file: it is left out of a ZIP, and a toast says how many were, and alone it says there is nothing to share.
- **Send…** hands the file saved in Documents to Android's share sheet (`android_share.send_to_app`):
  `ACTION_SEND` with the `content://` address MediaStore gave and leave to read that one file, so the app knows no messenger and needs no `FileProvider`, which would add an androidx library to the build.
  The sheet is the answer: no toast, but for a session left out, which Android's own toast says over the sheet (`toast.android_toast`; the app's would be under it).
  One that doesn't open says where the file is.

## Loading

- **The session detail opens at once** (#59):
  `SessionDetailFlow.on_session_select` (`app/ui/session_detail_flow.py`, the app's `_detail`) shows it in the tap's frame from the row History holds (`HistoryScreen.session`; `get_all_sessions` is `SELECT *`, and notes and renames update it in place):
  title, stats and notes, editable at once, with no full-screen spinner.
  Its band totals and graphs show a non-modal "Loading…" (each part's placeholder, until its own data is in)
  while the worker `_load_detail` reads the band totals (one `SUM` query, sent first), then the metric rows **once**
  — the formula replay runs over the same rows (`compute_session_formulas(sid, session, rows)` → `recompute_formula_series(..., rows)`)
  — and builds each graph's series, the raw-EEG tail and the markers off the main thread (`detail_sections.graphs.detail_graph_data`, pure).
  `_fill_detail(token, steps)` then puts one section in per frame (`Clock.schedule_once(…, 0)` from a callback runs next frame), the shown tab's graph first (`DetailGraphs.fill_order`), through `DetailGraphs.fill`.
  Every open takes a load token (`_detail_load`):
  a result for an earlier open, or for a detail no longer on screen (Back, another tab), is dropped, so opening B right after A shows only B.
  A failed load reports `session_detail_load_failed` and the parts still waiting say "Couldn't load this session's data." (`DiaryScreen.show_load_failed`): band totals that already arrived stay; the stats and notes keep working.
  The metric-row read (`SELECT *` into dicts) is nearly all of the graphs' wait.
  DB reads off-thread are safe (`check_same_thread=False` + WAL).
- Diary raw-EEG `_synthesize_waveform` synthesizes only the **tail** the graph retains (`APP.RAW_WAVEFORM_MAX`, a minute), starting the global sample index at the first kept tick so the tail is phase-identical to a full synthesis;
  it returns `(waveform, start_tick)` so raw markers map tail-relative.
  On a long session a full synthesis would compute ~99 % of its samples only to discard them.

## Band breakdown

- **Per-band power breakdown** (#8): the diary detail shows each frequency band's share of the whole session's power via `BandTotalsView` (`app/ui/widgets/band_totals.py`):
  a **sortable table** of band-colored share bars + a Share column (the power itself is not shown: the headset gives it in no unit), with a **Detailed (8 sub-bands) / Grouped (5)** toggle across the table's width.
  Each row's name has its frequency range in a smaller muted line under it (`range_text`, from `app/eeg/band_spec.py`, the one table of band keys, names and ranges), so the 68 dp name column holds the widest range, "7.5–11.75 Hz".
  It and Time at levels are one table style (`widgets/table.py`): `table_cell` for every cell (`F.SMALL`, a header in `TEXT_SECONDARY`, a value in `TEXT`), its value and share columns (`W_VALUE`, `W_SHARE`), and a `Divider` between rows.
  The `FoldChevron` right after its title folds it:
  `BandSection.set_collapsed` (from `FoldSection`, `app/ui/detail_sections/fold_section.py`, which Time at levels shares) detaches its holder (the table or its placeholder, which keeps updating while detached) and puts it back under the header;
  folded until the user opens it, saved per profile as `band_power_folded` in the settings registry, like `what_if_collapsed`.
  Its key before #188, `band_power_collapsed`, is not read: a save writes every setting, so it holds "open" for each profile that never chose.
  Computed **on read**: `DatabaseManager.get_session_band_totals(session_id)` runs one `SELECT SUM(<band>_raw)` over the per-tick band powers already recorded, so nothing is stored for it and the live tick path is untouched.
  A text size change re-sizes its rows and columns (`_fit_text_size`, the boxes `_box` recorded as it rendered), and a theme switch leaves it be: its colours are roles and its bar fills fixed.
  Grouping and sorting are pure view transforms: `grouped_totals(totals)` (alpha1+alpha2→alpha, etc.) and `band_rows(totals, mode, sort_by, descending)` build the ordered rows; `band_shares` is unit-tested too.
  Tapping a column header (`_HeaderCell`, a `PressBehavior` label) sorts (`band` = frequency order, `percent` = share, largest first); tapping the active column reverses.
  The active column's sort arrow uses the **MDI `Icons` font via Kivy markup**: geometric ↑↓ render as tofu in this Roboto build, the same constraint as the `»` legend marker.
  View state (`mode`/`sort`/`desc`) persists per user as the JSON setting `band_breakdown_view`: the widget's `on_change` → `BandSection.on_view_change` (a hook) → `SessionDetailFlow.persist_band_view`;
  restored when the detail opens (`on_session_select` → `BandSection.set_view_state`), before the totals arrive from the detail's worker, its first step (`_load_detail` → `BandSection.show_totals`).
  The live end-summary deliberately does **not** show it (fixed, full layout).

## Time at levels

- **Time at levels** (#160, `app/ui/detail_sections/levels.py` `LevelsSection`, over Band power): how long the value each tick was scored on spent in each 10-point band, under 80, 80–89 … 190–199, 200 and over, with each band's share of the session.
  The bands come from `app/session/level_bands.py` `band_times(values)`, a Kivy-free function over the ticks' values, `TICK_SECONDS` each;
  the rows run from under 80 to the band the highest value is in, the empty ones between included, so they add up to the session's ticks.
  The values are `what_if.scored_ticks(session, rows, series).values`, scored once in the detail's worker for the what-if and the levels alike (`_load_detail`), so an older session uses its saved metric and a program each segment's.
  A session `scored_ticks` can't replay (None: a formula the replay can't rebuild) shows `NOT_REPLAYABLE`, the what-if's own message; a scoring error shows it in both too.
  The table (`LevelTable`) is Level, Time and Share per row, a `Divider` between rows, its fixed columns `F.box`-sized and laid out again at a text size change, as the band table is.
  It is a `FoldSection`, as `BandSection` is: the title with its `FoldChevron`, the body or its placeholder (Loading…, or why there is none), and a fold saved per profile as `levels_collapsed`.
  A failure replaces only a section still waiting, so Band power's totals, which arrive before the rows whose load may fail, stay.
