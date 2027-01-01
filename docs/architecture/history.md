# History

The History screen: calendar/14-day chart, totals, the RecycleView session list, select mode, labels and sets.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## History screen

- **History screen** (`history_screen.py`): the title and its fold with the profile's badge (`profile_badge.title_row`), the chart area, the list heading, the select bar and the session list; its parts are in `history_sections/`.
  The screen owns the sessions History holds (`_sessions`) and the day filter, and gives both to its parts: `ChartArea` (`chart_area.py`, the screen's `chart_area`) and `SessionList` (`session_list.py`, its `session_list`).
  The chart is `CalendarHeatmap` (GitHub-style, by average shamatha) or `Last14DaysBars` (a bar per day) (`charts.py`), switched by Weeks / Days at the end of the period row.
  Over it stands its caption (`caption.py` `ChartCaption`): what the chart shows, "Average Shamatha", with no number of the period's,
  and the calendar's colour scale as five cells between 0 and 100+ (`ScoreKey`), as a colour alone gives no value.
  It says the same for each view and period, so a switch or a page moves nothing under it.
  Select mode takes the caption away, whose room the list needs at the largest text.
  The bars' axis runs 0 to 100 in steps of 20, to 200 in steps of 40 once a day shown is over 100.
  Both charts are as tall as the calendar is at the area's width (`CalendarHeatmap.height_for`), so a switch moves neither the totals nor the list under them;
  what more than one part uses, History's clock and a score's colour (`score_colour`, a day's cell and a session row's bar), is in `common.py`.
  Both take the same `day_avg` dict (`set_data(day_values)`) and the `on_day_tap` hook, so tap-to-filter works in both.
  The per-user setting `history_view_mode` (`"calendar"` | `"bars"`, default `"calendar"`) selects one through `ChartArea.set_view_mode(mode)`.
  **Totals table** (#58): Day / Week / Month rows around the filtered day, or today when none, then an All time row (`period_totals.ALL_TIME`, `date.min`–`date.max`, the same whichever day is shown);
  columns Total, On target, Best streak; a heading or value wider than its column wraps ("Best / streak" at the largest text size), its row as tall as its tallest cell.
  `app/ui/period_totals.py` is the pure model:
  `periods_around(day, today)` gives `(label, first day, last day)` for the day, its Monday–Sunday week (the calendar's) and its month, labelled "Wed 7 Oct", "28 Sep – 4 Oct", "October";
  a day or month of another year than today's says which ("Tue 30 Dec 2025", "December 2025").
  The list heading names a picked day the same way (`day_text(day, today)`, which the day row takes too), "Fri 9 Oct (3 sessions)".
  `period_totals(sessions, start, end)` sums `duration` and `time_above_threshold` and takes the max `longest_streak` (a streak doesn't span sessions) over the sessions whose day falls in the range;
  "on target" is each session against its own target, a program's segments and a moved threshold included (recorded since #83).
  Sessions from before #51 measured their time above on Meditation; the sum takes each as stored.
  A session's day is `session_day(session)` (`date_time[:10]`, compared as strings: ISO dates order as strings do), which the calendar's day buckets and the day filter use too;
  the totals run no query, only over History's own session list.
  `ChartArea.set_sessions` leaves the demo sessions out (`is_demo`), so they are on neither chart and in no total; the list shows them, each row's facts starting with "Demo".
  A day with only demo sessions is empty on the chart and its tap lists them, so paging back goes as far as the first session of either kind.
  The table is built once (`_build_totals`) and refilled by `_update_totals` from `ChartArea.set_sessions` (load, delete), `pick_day` (tap, Show all) and `follow_today`;
  `on_pre_enter` (also History's `ScreenHooks.resumed`: `Navigation.resumed` runs it when the app comes back onto History) runs `follow_today`, which re-runs `set_sessions` only when today differs from the day it last drew for (`_drawn_for`).
  The calendar, the bars, the totals and the list heading all take "today" from `history_sections/common.today()`, read through that module, so a test sets it in one place;
  an entry on the same day redraws nothing; a period without sessions shows "–".
  `ChartArea.place_for(page_width)` follows the page's width, folded away too, so the area comes back laid out for the page;
  it puts the table under the chart, or beside it (between the chart and the Weeks / Days buttons; `_TOTALS_BESIDE_W` = 290 dp, its widest texts) once the page fits the heatmap at its smallest cells next to it:
  `_TOTALS_BESIDE_FROM`, from the heatmap's margins, weeks and minimum cell, ~670 dp.
  On a landscape phone (~730 dp) the full-width heatmap is ~230 dp tall and leaves the list no room under it; beside the table it is ~170 dp.
  A narrower landscape window keeps the table under the chart, where the heatmap would otherwise draw beneath it.
  The chart row and the table (when under it) live in the `ChartArea` (vertical, `minimum_height` → `height`).
  The chevron right after the title, which takes its text's width (`_btn_collapse`, a `folds.FoldChevron` driven by a `folds.Fold`), folds the chart area away by **detaching** it from the page (`fold_away`) and puts it back under `_title_row`;
  the list takes the room, and nothing is hidden in place (a disabled or zero-height widget still takes taps).
  `FoldChevron` is the one fold button, also the session detail's: the accordion's chevrons, down open and right folded (`show_folded` through `StyledButton.set_icon`), "Hide"/"Show" without the icon font;
  It is `S.TOUCH` wide, the touch floor (an icon-only `StyledButton` narrower than ~36 dp would crop its glyph to a tick).
  Folding leaves the tapped day and the totals untouched.
  The state is the per-user registry setting `history_chart_collapsed` (`chart_collapsed` / `set_chart_collapsed` on the screen); the fold's `on_chart_collapse` hook persists it.
  **Select mode** (issue #7): a **Select** button enters it;
  `set_select_mode(on)` is the screen's (the list, the select bar and the heading's row);
  it re-syncs the rows on screen so each gains a leading checkbox (attached and detached, not hidden in place, which keeps the touch layer clean; no row is rebuilt, see [Session list](#session-list)).
  In select mode no row swipes, and the list's `_list_touch_down` router toggles a row's selection on tap, and Select all selects every session in the current filter, including rows never shown.
  A `RevealBox` action bar (Share N / Label N / Make a set / Delete N / Select all / Cancel) is attached only in select mode.
  It takes the fewest rows in which each button holds its text on one line (`StyledButton.fits_on_one_line`): one, the four actions over Select all and Cancel, three to a row, then two (`_lay_out_select_bar`, again at a width, text size or count change).
  **Delete N** (#57) → `delete_selected()` → `confirm_delete(ids, done)`, the one confirm for a session's delete (its detail's, its swiped row's) and the selection (one session: its `session_title`; several: the count and the days);
  then `on_delete_sessions(ids, done)`: `done(True)` ends select mode, a failure keeps the selection.
  The confirm is the shared `popups.confirm_popup`, which decides once: Kivy still delivers taps to a popup while it fades out, so a Delete tapped during the fade after Cancel would otherwise delete the selection.
  A selection survives a day-filter change: the count on the button and the confirm's day span show what goes.
  The selection is the list's: `toggle` (a row's sessions) and `select_all` go through `keep_selected`, its one change, which re-syncs the rows and reports the count (`on_selection`) for Share N / Delete N.
  **Share N** → `share_selected()` → the `on_share_sessions(ids, done)` hook with sorted ids → `ShareFlow.share_selected` ([sharing](session-detail.md#sharing)): one session is its CSV, several a ZIP;
  `done()` ends select mode once the file is saved, and a cancelled dialog or a failure keeps the selection.
- **The chart's period** (#44).
  Both charts are `DayChart`s that `_draw` `window(end)` for the one period end the `ChartArea` owns, read through their `period_source` hook:
  `period_end` is today plus `_period_offset` days (0 for today's page, negative for an earlier one).
  Kept as an offset, a page stays as many days back as the day moves on, still meeting today's, with no bookkeeping at midnight.
  A chart off screen doesn't draw (`_redraw` is a no-op while detached); `set_view_mode` draws the one it shows.
  It has to: upright on a narrow phone the calendar keeps its smallest cells, as tall as the bars, so a chart shown again lands where it was and no size or position change redraws it.
  A draw keeps the chart's labels (`_add_label` gives the next one its text, colour and box, a draw's spare ones are detached): a new label renders its text anew, and a chart draws again at each size, position, data, theme and text size change.
  A chart draws its cells, bars and lines in `canvas.before` and clears only that (`_clear`): Kivy draws a child within its parent's `canvas`,
  so clearing `canvas` takes out the labels it keeps, and every draw after the first showed none (`tests/test_history_charts.py`).
  - **Windows:** `Last14DaysBars.window(end)` is the 14 days ending at `end`.
    `CalendarHeatmap.window(end)` is `WEEKS_VISIBLE` (18) whole weeks from a Monday, the last one `end`'s, but never past today:
    drawing only up to `end` would leave each page's last-week days after `end` on no page, since a page steps 18 weeks.
  - **Paging:** `shift_period(direction)` steps the shown view's `step(end, ±1)` (14 days or 18 weeks).
    Forward stops at today (an offset at or past 0 becomes 0); back stops once the window holds the first session (`_first_day`, from the day buckets).
  - **Controls:** ‹ and › (`C.ACTION` glyphs on the card, so a disabled one greys) around the period's dates (`period_totals.period_text`: `day_range`, the totals' week format, plus the year wherever it isn't today's);
    a tap on the dates goes back to today.
    `place_for` places the row with the table: upright, over the chart inside `_graph_wrap`, so `_graph_row` is the chart's height plus `_PERIOD_H` (`_fit_graph_row`);
    sideways, over the table in `_side_col` beside the chart, which is taller than both, so the list loses nothing.
    Switching views keeps the period end; another profile (`load_sessions(keep_filter=False)`) starts at today, like the day filter.
  - **Drawing:** each day is one `_draw_cell` (the picked day's outline, then the cell, whose rect a tap hit-tests);
    the labels (a month over its first week, a bar's day and score) are placed from those recorded rects, so a label can't drift from its cell.
  - **Touches:** `DayChart` grabs a touch on the chart, a wheel tick excepted, and decides on the lift.
    A sideways move of at least `_SWIPE` (40 dp), more sideways than vertical, pages (right brings earlier days in);
    one within `_TAP_SLOP` (20 dp) is a tap on the day under where the finger came down;
    anything between does nothing, so a swipe that starts on a day picks none.
    A tap only reports the day (`on_day_tap`); the outline is the day filter's (`ChartArea.pick_day` → each chart's `select`).
    The day filter doesn't follow the period: a picked day stays picked on any page, named by the date label over the list.
- **Labels** (#161, #169).
  The screen holds the profile's sessions (`_all`, `all_sessions`) and the label filter (`_label_filter`: each picked label's id, or `NO_LABEL`, to its name), and `_sessions` is what the filter lets through (`_show_labelled`):
  the chart's days, the totals and the list (a picked day's) all take it, so the three always show the same sessions.
  A session shows when it carries any of the picked labels, matched by name (`session["labels"]`, attached by `history_flow.sessions_for_view` from `db.labels.by_session`) with `casefold`, or has none while `NO_LABEL` is picked; no pick shows every session.
  The filter's button sits in the list's heading row, between Show all and Select, next to the list it filters whether the charts are unfolded or not:
  the heading sits beside the buttons while the room they leave holds its widest word, wrapping there with the row as tall as it, else on a line of its own over them (`_place_heading`): beside them a word of it would break mid-word.
  The button always opens the app's list (`on_label_filter`): "Label" with a menu glyph while nothing filters; one label's name, or "2 labels", in `SELECTED` while something does, cut to `_LABEL_BUTTON_MAX` (150 dp, `fit_to_width`).
  The heading names the picked labels before the day ("Morning or No label · Fri 9 Oct (2 sessions)"; three: "Morning, Evening or No label").
  A selection keeps only the sessions the filter shows, as for another profile: Share N, Label N and Delete N act on what is listed.
  Another profile starts with no label filter (`load_sessions(keep_filter=False)`).
  `set_labels(labels_by_session)` takes each session's labels after a change: rows whose labels changed are re-derived in place (`SessionList.update`), so the list keeps its scroll position;
  while labels filter it, the filtered set is rebuilt, since a session may have gained or lost one.
  A `label_filter` passed with them replaces the filter in that same rebuild: after a rename the sessions already carry the new name the filter looks for, so the selection keeps them.
  Select mode's **Label N** (between Share and Delete) sends the sorted selection through `on_label_sessions`.
  `LabelsFlow` (`app/ui/labels_flow.py`, the app's `_labels`) is the app's side: one `LabelPicker` at a time, for the filter (`pick_filter`: All sessions, each label with its count, No label) or for some sessions (`label_sessions`, a detail's `label_session`).
  The filter list only filters: no pencil, bin or New label.
  It opens with the filter's ticks (All sessions ticked while none is); a tap ticks or unticks a row, All sessions unticks every label, and the ticks become History's filter when the list closes, by Done or a tap outside (`on_close`).
  For sessions a label's row is marked by how many of them carry it (a tick: all, a dash: some), and a tap puts it on all of them, or takes it off when all carry it.
  A typed name adds a label and puts it on them; a name a label already has, in any case, puts that label on them and a toast says so (`exists_message`: "'Morning' already exists: both sessions have it now").
  A rename to a name another label has (in any case) is refused with a message; a delete asks first and its sessions stay; a rename or delete of a filtering label renames it in the filter or takes it out (`_filters_follow`, which hands History's new filter to `_changed` to apply with the labels).
  A name stops at `MAX_NAME` (40 characters, arbitrary: on a 392 dp phone about 30 fill one line of a row at Larger text and about 45 at Normal, so 40 stays within two) while it is typed or pasted, in the New label field and the rename; a longer name from the old free-text tags stays as it is.
  No count is capped: a label is one row and each pairing one row, the detail's chips wrap onto more lines, and a History row shows what fits on its line and then an ellipsis.
  `LabelPicker` (`app/ui/widgets/label_picker.py`) builds its rows once per set of labels: a tap that changes only marks and counts (`show` with the same keys and names) updates each row's text and glyph in place, so a tap's cost doesn't grow with the list; an add, a rename or a delete rebuilds them.
  Every row keeps the mark's slot whether marked or not (`StyledButton`'s `icon_slot`), its name left-aligned in one weight, so a tap moves no name; a row grows with a name that wraps (`grows`).
  Its bin and pencil call the flow's handler when tapped (`_delete`, `_start_rename`), never a hook read while the list is built, before the flow wired it ([ui-theme](ui-theme.md), **Hooks**).
  A profile without labels reads "No labels yet: name one below." over New label.
  After every change `_changed` shows the labels as stored in History's rows, the open detail's chips and the list.
- **Sets** (#162).
  A set combines sessions into one row and leaves each session as it is; how sets are stored, combined and kept at two sessions or more is in [storage](storage.md) (`SetStore`, the database's `sets`).
  `sessions_for_view` puts each session's set in `session["set_id"]`, and `HistoryFlow.refresh` hands the names to `load_sessions(..., set_names)`.
  The screen keeps them (`_set_names`) and builds the list's rows with `session_set.list_entries(shown, all, names)`: each shown session in no set, and once each set any shown session is in, with all its members (`SessionSet`, Kivy-free, `app/session/session_set.py`), newest first, a set at its first member's start.
  So the label filter and the day filter show a set when any of its sessions passes them, with every session it holds; the charts and totals take `_sessions` as before, each session once.
  The heading's count is of the sessions its rows stand for (`_show_count`), a set's all, as the set's row and Select all count them.
  A set's row is its first start, the name given to it, and the row its sessions add up to: how many they are, the total length, the longest streak within one session, their metric unless it is Shamatha, Mixed when they differ, their average by length, their curve end to end, their labels.
  In select mode a set's row stands for its sessions: the selection holds session ids, a tap toggles all of them (`SessionList.toggle`), its checkbox is ticked while all are, and Share N, Label N and Delete N act on them.
  **Make a set** (`combine_selected`, `on_combine_sessions`) needs two sessions or more that are not just one set's (`_combinable`).
  A set is renamed and deleted in its [detail](session-detail.md#set-detail); its delete asks Cancel, Ungroup or Delete N (`confirm_delete_set`, `popups.choice_popup`, which decides once as `confirm_popup` does, built on it), Delete N going through the one delete path.
  `SetsFlow` (`app/ui/sets_flow.py`, the app's `_sets`) makes every change of a set (combine, rename, ungroup, a session's removal) and ends each in `_changed`:
  `HistoryScreen.set_sets(membership, names)` changes the list in place (`SessionList.replace`, which keeps the scroll position and the selected sessions still listed), and the detail showing a set opens it again, or goes back once it is gone (`SessionDetailFlow.sets_changed`).
  `remove_sessions` ungroups in the model a set the delete left with one session (`drop_single_sets`), as the database did.
- **The app's side** is `HistoryFlow` (`app/ui/history_flow.py`, the app's `_history`), whose methods are the hooks of the screen and its parts:
  the list's reload (`refresh`, only when marked dirty unless forced; entering History runs it), a session's notes (`save_notes`), rename and the one delete (`delete_sessions`).
  Taking sessions out as files is `ShareFlow`'s ([sharing](session-detail.md#sharing)).
  It tells the app only what the app owns: a delete reports its ids through `on_sessions_deleted`, so the Session screen drops a session it shows.

## Session list

- **The History list is a RecycleView** (#42):
  `SessionList`'s `_SessionRecycleView` (`StableScrollView` + `RecycleView`) holds one data item per shown session or set (`_item(entry)`: its key (a session's id, or `("set", id)`), the session ids it stands for, the texts below, score colour, `card_h`, `height`);
  its head is two lines, a small [score curve](#score-curves) and a number; the name given to it, its labels (`session_labels_line`, in `C.LABEL`) and its notes follow at the row's full width, a line (`_LINE_H`) each, only when it has them;
  the texts are `session_labels`': `row_title` ("Wed 23 Dec · 07:05", the day as the totals name it), `row_facts` (a set's count, the length, the longest streak, and last the metric or program unless it is Shamatha: a name of any length is what a narrow row cuts),
  `row_number` (the average score; for a program or a Mixed set, which have no one average, the share of the time on target, "35%") and `given_name` (none while the name is the default one, so the headset's name, the same on every row, is only on the session's page);
  it builds `_SessionRow` widgets only for the rows on screen, reused while scrolling.
  So a load, a day filter, Show all or Select/Cancel costs the rows on screen, not a widget tree per session (16 widgets each, seconds on the phone with a few hundred sessions); a load shows no spinner.
  A row opens its session, in select mode selects it, or slides aside off its bin ([below](#swiping-a-row)): what else is done with one session is on its [detail](session-detail.md#detail-screen).
  State a row shows but the session doesn't own (`_select_mode`, `_selected_ids`) lives on the `SessionList`, and `_SessionRow.sync(owner)` applies it from `refresh_view_attrs` **and** `on_parent`:
  Kivy reuses a row that returns to the index it last showed *without* calling `refresh_view_attrs`, so it would keep the checkbox of a change made while it was off screen.
  The row keeps its owner as a `weakref`: Kivy keeps unused rows in a module-level cache, `kivy.uix.recycleview.views._cached_views`;
  a strong owner would keep every dropped list, and through it its History screen, alive, re-rendering its labels on each text size or theme change (`tests/test_history_list.py` checks it).
  `_sync_rows()` re-syncs the visible rows after a select-mode or selection change (no data change, no new widgets).
  Every list operation is a data update: `SessionList.show` (a new list, from the top, under the screen's heading);
  `remove_sessions(ids)` drops the model entries (`_all`, `_sessions`), and `SessionList.replace` gets the rows for the same filters, the selected ids still listed;
  it refreshes the header count and the charts' `day_avg` (`ChartArea.set_sessions`), and keeps the scroll position and any day filter;
  `SessionList.update(key)` re-derives one item (a session's own row or its set's) after its name, notes or labels change.
  `load_sessions` keeps only selected ids that are in the new list: another profile's would be shared with it.
  Row height comes from the data, not from measured widgets: `_ROW_H` for the head and `_LINE_H` for each line under it (a line the session doesn't have is detached, not emptied);
  every row label is one line, cut with an ellipsis (`shorten`).
  **Kivy's ScrollView rescales an overscroll** (the blank list, rows built and none visible until restart, #56):
  on every content-height change `_update_effect_y_bounds` re-derives the effect's pixel position as `max * scroll_y`, and past an edge `scroll_y` is outside [0, 1];
  while the list is overscrolled (a fling past the end) and its height changes, the overscroll in pixels grows with the list, the damped-scroll spring pumps it further and the view runs off the content.
  The content height comes from the data, but still changes under the user (a delete, the select bar showing).
  So when it really changes `StableScrollView._update_effect_y_bounds` keeps the **pixel offset from the top** (no overscroll growth, no rounding drift, nothing sliding under the finger);
  when the bounds are unchanged it defers to Kivy, which calls it on every touch start/stop: a clamp there would kill the normal edge bounce.
  A new list starts with `effect_y.reset(effect_y.max)` (top, velocity and overscroll 0), since a fling still in flight overwrites an assigned `scroll_y`.
  Scroll programmatically through the effect (`effect_y.reset(effect_y.max * y)`): an assigned `scroll_y` leaves the effect's value behind and its next update moves the list back.
  Any other ScrollView whose content changes while the user may be scrolling needs the same override.
  The day filter has one owner, the screen's `_set_filter(date | None)` (the filtered day; through `ChartArea.pick_day` both charts' outline and the totals; the Show-all button).
  A reload of the same profile keeps it (`load_sessions(..., keep_filter=)`, decided by `HistoryFlow._history_view`); another profile clears it.
  `_activate_user` and a profile's delete (`_on_profile_deleted`) mark History dirty (`HistoryFlow.mark_dirty`).
  `_sync_date_row` lays out the list heading's row: Show all attached only while a day is picked, Select only outside select mode, each detached otherwise;
  a button hidden in place would keep its room beside the heading, which then wraps, and its taps.
  `SessionList.show` sets `_shown` even for an empty list (then `_empty_label` shows): a stale `_shown` would let Select show and share the previous profile's sessions.
  The empty list's message comes from History (`empty_list_text`): what filters it, the day, the label filter or both, or "No sessions yet" over a button to the Session screen (`offer_start`, `on_start`); it wraps at a larger text size.
  `_log_list_state` logs the session count, the row widgets, list and viewport height, `scroll_y`, the scroll effect's value, bounds and velocity, `chart_h`, `chart_w` and `page_h`, 1 s after a new list (`settled`, cancelled by the next list).
  `chart_h` is the chart row, the chart's height plus, upright, the period row's and the gap under it (`_PERIOD_H`, `S.TOUCH`, and `S.GAP`): the bars' fixed 132 dp, the calendar's width-derived (~150 dp upright).
  `chart_w` is the calendar's width: Kivy's default 100, or 0, while the 14-day bars are shown, since the calendar is then detached.
  Kivy's scroll effect rounds a resting position to a whole pixel, so with a list of fractional height its top is within a pixel of `effect_y.max`, not on it.
- The list sits in a `ScrollJump` ([ui-theme](ui-theme.md)): while it scrolls, a round arrow button over its bottom centre jumps to its top or its end.

### Swiping a row

A row dragged to the left slides off a bin at its right end, the app's `delete_button()` at its own size, centred on the row (#210, `history_sections/swipe_rows.py`).
`SwipeRow` is the row's side: its front (the card), its button, and `slide`, how far the front is to the left;
the button is built at the row's first swipe and attached only while `slide` is over 0, so at rest nothing under the card takes a tap.
`SwipeListView` is the list's, and decides what a finger does:

- **A row acts as the finger lifts.**
  Kivy's ScrollView hands a finger that has rested for `scroll_timeout` (250 ms) to what is under it, a press; the list doesn't (`_change_touch_mode`), or a scroll or a swipe that begins slowly would open the session.
  The finger reaches the rows only at its lift, when it has gone no further than `scroll_distance` (20 sp).
- **Past that distance it scrolls or swipes, by the way it has gone further**, from where it came down.
  Kivy adds up every step along the list, there and back, so a slow swipe by a shaking finger would turn into a scroll.
  A sideways finger belongs to the row it came down on until it lifts; in select mode, or on a closed row dragged to the right, it does nothing, and is no tap either.
- **The last finger to land has the list**: while one rests there, Kivy would give the next one to the row under it at once, a tap.
  A list still bouncing past its top or its end comes to rest at once, or the bounce would count as a scroll and close the row.
- **Let go past half of `reach`** (the button's width and `S.GAP`) **the row stays open**, else it slides back.

`swiped` is the key of the one open row, or of the one under a finger: it belongs to the list, since its rows are reused, and a row put on screen takes its `slide` from it (`_SessionRow.on_parent`).
What closes it:
a finger that comes down anywhere else in the window, the bottom tabs included (`_close_unless_on_it`), and then does what it does there, so a tap on another row opens that one;
a tap on the row itself, which doesn't open it;
the list scrolled by more than `_STILL`, as a resting scroll effect still rounds its place to a whole pixel;
select mode, a new list or one changed in place, and leaving the screen.
The bin closes the row and asks: a session's through `confirm_delete`, a set's through `confirm_delete_set`.

### Score curves

A row's curve (`history_sections/score_curve.py` `ScoreCurve`) is the session's score in `CURVE_POINTS` averages, over the target it was scored against, a set's sessions end to end.
The line has the scored metric's colour on the graphs (`METRICS_COLORS`), a neutral one for a program or a Mixed set, and the target line the graphs' (`C.THRESHOLD_LINE`).
Every row with a target up to 100 has one scale, 0 to `CURVE_TOP`, so rows compare; a higher target's is as much over it (`CURVE_HEADROOM`), or a session on it would be drawn at the edge.
A tick outside the scale counts as its edge before it is averaged, since a formula's one wild tick can be thousands of times the rest.
A session from before ticks kept their score draws its Shamatha, with no target line.

- **Read off the main thread, once**: a row shown for the first time asks for its curve (`SessionList.curve`, the `on_curve` hook) and draws none until `show_curve` brings it.
  `RowCurves` (`app/ui/row_curves.py`) reads the last asked first, one thread for as long as there is something to read: after a fling those are the rows on screen.
  The list keeps every curve read: an ended session's ticks don't change, and History never lists the running one ([session](session.md)).
  A set's key is its sessions' ids, so a changed set has a curve of its own.
- **Averaged in SQLite** (`DatabaseManager.get_score_curve`): a query that returned every tick would take the GIL a tick at a time, against the scroll.
- **The title is never cut for it**: `_SessionRow._fit_curve` gives the curve what the two lines beside it leave, up to `_CURVE_W`;
  where that is under `_CURVE_MIN_W` it takes `_CURVE_MIN_W` and the facts are cut instead, and with no such room beside the title either (a narrow phone at the largest text) the row has no curve.
