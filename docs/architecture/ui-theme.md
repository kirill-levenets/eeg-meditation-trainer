# UI foundation: theme, widgets, modals

Navigation, the theme system and its runtime switches (colour role, text size), shared widgets, and the one modal style.
Hard rules are summarized under **Invariants** in [CLAUDE.md](../../CLAUDE.md); this file holds how the subsystem works and why.

## Navigation and theme

**Navigation:** 3-tab bottom bar (Session / History / Settings) via `BottomNav` (`widgets/bottom_nav.py`).
With no active user the first-run popup (the user gate) is shown.

- **Theme system** (`theme.py`): the `C` colour accessor (4 palettes: Dark blue, Dark green, Light cream, Light green), `F` font sizes, `S` spacing.
  The widgets built on it live in `app/ui/widgets/`:
  `StyledButton` (`styled_button.py`), the popups and in-screen modal cards (`popups.py`), folds (`folds.py`), the Settings accordion (`accordion.py`), a long list's jump button (`scroll_jump.py`), the bottom nav (`bottom_nav.py`) and rows (`rows.py`: presets, `SliderRow` (a slider between − and +), the inline rename, `StatRows`, the stats rows the end card and the session detail share).
  `format_duration(seconds)` shows seconds under 1 min, minutes under 1 h, hours otherwise.
  `make_scroll_popup(title, rows, footer=None, *, width_hint=0.85, auto_dismiss=True)` builds every list-style select dialog (the series picker, the label list, the pick-one lists, the duration and target popups):
  the `rows` scroll inside a `ScrollView` with the `footer` pinned below, the popup as tall as they are, capped at `POPUP_MAX_HEIGHT` (85% of the window) so long lists scroll instead of overflowing.
  The popup follows its rows' and footer's heights, so a row its layout sizes a frame later (the label list's rows) or one that changes while it is open is shown whole;
  a row widget with no height takes `S.TOUCH` (48 dp), but a layout (one with `minimum_height`) keeps its own, so an empty one stays empty.
  `make_message_popup` is the one message modal, built on it (see **Modals**).
  `pick_one_popup(title, options, current, on_choose, empty="")` is the list to pick one from (a sound, a segment's metric, a saved formula, a program): left-aligned rows (`pick_row`) with a tick on the current one, or `empty` saying what puts one there.
  `value_popup(title, rows, slider, set_text=, on_set=)` is the popup a number is set in (the duration, the target): quick picks in `rows` set it at once, a `SliderRow` any other value, by a button that names it ("Set 25 min").
  Custom widgets: `StyledButton` (rounded, press feedback, MDI icons; `circle=True` for a round icon button), `Card`, `Divider`, `ThemedAccordion`, `PresetRow` (`cells=n` centres a short row between empty cells, a grid's last row keeping its button width), `RevealBox`, `BottomNav`.
  `neutral_button(text)` is an action beside a view's prominent one, or one of several alike (Pause beside Stop, Select mode's Share and Label, a formula slot's Apply and Save): a grey tint, no colour of its own.
  `delete_button()` is a list row's bin, `rename_button()` its pencil, and `danger_button(text)` a destructive action on a page or a card (Delete session, Restore database): the danger colour on the quiet fill, its confirmation's button on the danger fill.
  A `StyledButton` with `tonal=True` is a tint of its colour with its text in the colour; `text_button(…)` is a view's low-emphasis action, its text alone until pressed.
  A theme switch repaints everything live, with no screen rebuild, by colour role (see **Theme colours** below).
  `StyledButton` resolves its text/icon colour by **role**, re-applied on a bg or theme change:
  no `text_color` (or `text_color = None`, which returns to it) is **AUTO**, `readable_fg(bg_color)`, the light or dark glyph with the higher WCAG contrast against *that button's* background;
  the softer near-white or near-black where that reaches `TEXT_FLOOR` (4.5:1), else pure white or black: a mid-tone fill (Light cream `ACTION`, Dark green `ACTION_DIM`) held the softer two under it.
  A palette `text_color` (`C.X`) follows the theme through `ThemedMixin`; any other colour is fixed.
  A **selected** state is a `SELECTED` fill with AUTO (`text_color=None`): `C.TEXT` on a bright fill is 1.5–2:1 in the dark themes.
  **Disabled** dims label and icon to a 60/40 blend of `readable_fg(bg)` into the disabled `C.BG_CARD` fill, at least ~4:1 in every theme (the theme's `C.TEXT_MUTED` washes out on light cards).
  The dimmed colour goes to the labels' **`disabled_color`** as well as `color`: Kivy's `Label` draws `disabled_color` (default white@.3, invisible on light cards) whenever the widget is disabled.
  One method writes the label and icon colour, `_paint_glyphs` (on a redraw and a text colour change): a second writer that ignored the disabled state showed live text on a disabled button.
  **Pressed** darkens the background (glyph colour unchanged) **and** raises an edge-visible press ring (issue #33), since a darker fill alone is hidden under the fingertip:
  `on_state` snaps `_ring_alpha` to `_RING_MAX` on `down` and `Animation`-fades it to 0 over `_RING_FADE` on release, so the cue lingers after the finger lifts.
  The ring is a `Line` drawn in `_redraw` at `_ring_rgb()` = `C.TEXT`: its contrast derives from the **surrounding surface** (light on dark themes, dark on light), NOT the button fill, the same rule as the graph expand glyph;
  `readable_fg(fill)` would give a dark ring on a bright button that vanishes on a dark theme.
  A pressed tonal button deepens its tint instead (12 % of its colour over the surface at rest, 22 % pressed): its text is in the colour itself, which a darker fill would hide, and is brought to `TEXT_FLOOR` on its pressed tint over a card and over the screen (`_glyph_color`, `with_contrast`), which holds at rest.
  A button at the touch floor or taller is drawn 4 dp in from its top and bottom (`painted()`, `painted_inset`): a 48 dp box to touch, a 40 dp shape to see, its text inside the shape (`tests/test_text_size.py`); a row across the screen (`fills_box=True`, a fold's heading) fills its box, and a circle is drawn 4 dp in from its sides too.
  `chosen=True` marks the option in use among several side by side (a length, a program): a ring and a tick in `SELECTED`, on the fill it had.
  **`RowButton`** is a button that holds what is laid out in it, several texts or a drawing, and is tapped as a whole: a card, a list's row.
  It is as tall as that is; the labels given to `tint` take the button's own colour, any other keeps its role; a row that can be `chosen` leaves `TICK_ROOM` free at its right.
  Roboto in this build has no arrows or geometric triangles (`→`, `↑↓`, `▶` render as tofu); `tests/test_help.py` checks the help files against the font.
  **`RevealBox(content_height)`** is the touch-safe way to show a row conditionally: `set_content(*widgets)` once, then `reveal(bool)`;
  it **detaches** the children when hidden (an empty box at height 0) rather than collapsing them in place.
  Never hide interactive content with `height=0`/`opacity=0`/`disabled=True`:
  Kivy's `Widget.on_touch_down` does `if self.disabled and self.collide_point(...): return True`, so a hidden-but-attached disabled widget *consumes* taps on whatever it overlaps (a known Kivy bug, unfixed in 2.3.x);
  `on_touch_up`/`on_touch_move` ignore it without consuming.
  `tests/test_touch_regression.py` enforces this:
  it mounts screens in a real window and flags actual dead zones, the collapse-in-place anti-pattern (a disabled, collapsed container still holding interactive children) and attached invisible interactive widgets.
- **A role of `C` says what it means, not its hue** (rule 10 of [ui-design](ui-design.md); the list stands over the palettes in `theme.py`):
  - actions: `GO`, a view's one prominent action (Start, Stop, OK, Save); `ACTION`, anything else to tap; `DESTROY`, what deletes or replaces something saved; `GO_DIM` and `ACTION_DIM`, that fill pressed or a second action's;
  - `SELECTED`, the option picked, the active tab, the field in focus; `LABEL`, a session's labels;
  - statuses: `WARNING`, something is wrong or needs the user (a form's error too); `STATE_*`, `SHAMATHA`, `CONNECTED`, `CONNECTING`, `RECORDING`, the state of the session or the headset;
  - lines: `THRESHOLD_LINE` and the metrics' own.
  Two roles may have one hue in a palette; a use is moved to a role by its meaning, so a palette can part them.
- **Contrast** (rule 2 of [ui-design](ui-design.md)) is computed with WCAG's formula (`theme._contrast`), never estimated.
  `with_contrast(rgb, bg, floor)` keeps a colour's hue and saturation and moves its lightness only as far as reaches the floor on `bg`.
  A palette gives each role drawn as text or a line on a surface (`_ON_SURFACES`: the series and state colours, the threshold's line, `TEXT_MUTED`, `ACTION`, `WARNING`, `DESTROY`, `STATE_NEUTRAL`) its hue;
  `THEMES` holds each palette through `_readable`, which brings those roles to `TEXT_FLOOR` (4.5:1) on every surface (`_SURFACES`: `BG`, `BG_CARD`, `BG_INPUT`, `GRAPH_BG`), darker on a light theme, so a series' name in its line's colour reads and its line with it.
  `GO`, `SELECTED` and `LABEL` take `ACTION`'s readable colour, the theme's own hue: Start is blue in Dark blue and Light cream, where green is left to the statuses (on target, connected).
  Darkening moves hues of a like lightness together, so the series' base colours are picked for what they become: a program's lines (`PROGRAM`, `PROGRAM2`, `PROGRAM3`) and `CUSTOM3` stay at least 10 apart in CIEDE2000 from every other line in every theme (`test_a_graphs_lines_stay_apart_in_every_theme`).
  The bands have roles of their own (`BAND_*`, eight bands and the three groups that hold two), on the graphs and in the band table alike, under the same two rules.
  A text field's hint is `TEXT_MUTED` (Kivy's grey is under 4.5:1 on every theme's field).
- **Theme colours** follow a runtime switch by role, not by snapshot (#38).
  `C` is a `_ColorAccessor`; every colour read from it (`C.BG_CARD`) is a `ThemeColor`, a tuple that also carries its `role`; `list()` or a slice of it is a plain, fixed colour.
  A widget colour property given one records the role and is re-applied from the new palette on every `C.set_theme(name)`;
  applying the theme already active is a no-op (every profile activation applies its stored theme).
  Any other value stays fixed, and assigning a literal later drops the role.
  `ThemedMixin.__setattr__` records the roles; it is mixed into `ThemedLabel`, `ThemedTextInput`/`CenteredTextInput`, `StyledButton`, `Card`, `Divider` and `ThemedPopup`, and covers these properties:
  `color`, `disabled_color`, `bg_color`, `bg_pressed`, `text_color`, `background_color`, `foreground_color`, `cursor_color`, `hint_text_color`, `selection_color`, `title_color`, `separator_color`, `overlay_color`.
  A role resolves in the current palette at assignment, so a `C.X` stored before a switch (e.g. `PresetRow`'s selected colour) still paints the new one.
  Every Label and TextInput in `app/ui` is the themed one: `tests/test_theme_switch.py` fails on an import from `kivy.uix.label`/`kivy.uix.textinput` outside the modules that build the themed widgets:
  `THEMED_LABEL_MODULES`, which are `theme.py`, `widgets/styled_button.py` and `widgets/popups.py`.
  Canvas: `ThemedColor(C.X, alpha=None)` is a `Color` instruction that re-reads its role on a switch, and `fill_background(widget, C.X)` is the one background fill for screens and overlays.
  Widgets that rebuild their canvas from the palette on redraw register that redraw with `C.add_listener` (once however often registered):
  `ScrollableGraphWidget`, the History calendar and 14-day bars, `StyledButton`'s disabled or tonal fill, press ring and choice ring.
  Listeners run after the roles are re-applied; a bound method is held weakly and its entry drops itself when the widget dies; a failing listener or widget repaint is logged without stopping the switch.
  Kivy itself holds a lambda strongly (`Clock.schedule_once`: until it runs; `bind`: while its object lives) and a bound method weakly, so a lambda handed to anything that outlives the widget keeps the widget alive as long.
  To save and restore a themed colour use `widget.assigned_color(prop)`: a `list()` copy freezes it.
  Code that keeps colours and unpacks them into canvas `Color`s draws `C.resolve(color)`, a palette colour in the current palette and anything else as it is:
  module-level series dicts like `graph_kinds.METRICS_COLORS` are read once at import, and `ScrollableGraphWidget.series_color` resolves them, so a line and its legend swatch agree.
  The highlight of Settings → Display's theme is a listener, so it also follows a theme applied by a profile switch.
  `build()` builds the UI in `startup_theme(db)`, the startup profile's theme (see [storage.md](storage.md#per-user-settings)), so loading that profile applies the theme already showing.
  `tests/test_theme_switch.py` shows each screen in one palette from its default view (each screen is built once per module and handed back reset to that view, `tests/_shared_screens.py`);
  it switches and checks every widget colour property and canvas `Color` for a colour from the old palette:
  after the switch and after each state reachable later (every Settings section opened, the summary card, select mode, both History views, every session-detail tab).
  A switch looks at every themed widget alive, dead ones not yet collected included, so the module starts by freeing what earlier modules left:
  `tests/_app.py` `drop_dead_widgets` runs their pending Clock events, which hold some of them strongly, then a collection.

- **Text size** (`F`, #76) follows a runtime change the way colours follow a theme switch.
  Every font size comes from `F`:
  the roles (`F.BODY`, `F.SMALL`, …) and `F.px(n)` for a size off them (a graph's canvas labels through `_make_text_texture(size=…)`, Kivy's own defaults: `ThemedLabel` and `ThemedTextInput` default to `F.px(15)`, Kivy's 15 sp).
  The roles follow Material's type scale on a phone: `BODY` 14 (body medium), `SMALL` 12 (a button's label), `TINY` 11, the smallest text (label small, Apple's minimum); the page margin `S.PAGE_PAD` is Material's 16 dp.
  Each is a `FontSize`, a float that also carries its `base` (its size at the normal text size) and its `cap`; arithmetic on it is a plain, fixed size.
  `ThemedMixin.__setattr__` records a `font_size` or `title_size` given one in `F._sized` (widget → {property: (base, cap)}) and stores the plain size:
  Kivy's numeric properties reject a float subclass, so a `FontSize` given to a widget that isn't themed raises at once.
  Any other value drops the record and stays fixed: `F.glyph(n)` is an icon in fixed chrome (the bottom nav's 48 dp bar).
  A size read before a change (a `LegendBar`'s stored `F.TINY`) still resolves at the size in use.
  `F.set_scale(scale)` (a no-op for the size in use, which a profile load applies at startup) re-sets the roles, re-applies every recorded size on the window (the rest as it is next shown, as a theme switch does), then calls the listeners registered with `F.add_listener`:
  `Listeners`, the registry `C.add_listener` uses, with the same rules.
  The listeners are what was sized from text when drawn:
  the graphs redraw (their labels and the margins those take), the band table re-sizes its rows and columns, History's charts redraw, the saved card re-lays its notes field, the Session screen's status line re-fits, the Settings picker selects the size in use.
  A `StyledButton`'s text and icon labels are plain Kivy labels that follow its `font_size` and `bold`.
  `text_size` is a per-profile registry setting whose getter and setter are `F.SCALE` and `F.set_scale`, so the picker and a profile switch both apply it at once (the sizes on offer are `TEXT_SIZES`, 100 / 125 / 150 %);
  `build()` builds at `startup_text_size(db)`, the startup profile's size, so loading that profile changes nothing it just laid out.
  `tests/test_text_size.py` fails on a size given directly (`font_size=dp(…)`, `sp(…)`, a bare number, Kivy's string units), which would ignore the setting.
  The app doesn't follow Android's system font size: every size is `dp`.
- **A theme switch or a text size change reaches at once only what is on the window**: the screen shown, the bottom nav, open popups.
  A themed widget off it (on another screen, in a folded section, in a closed popup, a list's row in its cache) waits in `theme._OffWindow` until its tree is next attached to the window;
  then, inside that `add_widget` and so before the frame is drawn, it takes the colours and sizes in use, and after them the listeners it missed run.
  A listener that is a widget's method waits with its widget and runs once for a switch and a size change both; any other listener runs at once.
  Re-rendering the text of every screen at once froze a phone for about a second at a profile switch to another theme and text size (#176).
  The widget and everything above it are watched (their `parent`), so a widget moved to another tree meanwhile takes the change with that tree:
  History's select bar deals its buttons into other rows once it has a width, and a text size changed before History was first shown reached only the buttons still in their first row.
  A size measured before the attach is the old one: an owner that lays out a detached part by its text does it again once the part is attached (`HistoryScreen.set_select_mode`).
  Kivy keeps unused rows in one cache for every list of a row class and hands them to whichever list asks; the app has one History list, but the tests build many, so `tests/conftest.py` empties that cache before each test.
  `tests/test_theme_switch.py` checks a widget off the window keeps them and takes them as it is attached, one moved to another tree meanwhile takes them there, a switch renders no text off the window, a waiting listener runs once, and a profile pick with another theme and text size reaches each screen as the app opens it.
- **Boxes that hold text follow it; text in a box that can't stops growing.** At 150 % a fixed box cuts text off or wraps it, so:
  - a layout sized to its children is so from the start (`fit_height_to_children(layout)`; `tests/test_design_rules.py`): Kivy leaves one that has never had a child at its default 100 px, a blank under an empty list;
  - a multi-line label takes its text's height (`fit_height_to_text(label)`; the same test fails on a multi-line `ThemedLabel` with a fixed height);
    a label whose text is placed by its `halign`/`valign` lays it out in its whole box (`text_fills_box(label)`), and one that only wraps at its width binds that alone (`text_wraps_at_width(label)`, which `fit_height_to_text` builds on);
    a line for a message set after it is built is `message_label(padding_y, …)` (Settings › Device's pick prompt, the profile name prompt, a custom formula's status): fitted the same way, its room above and below as padding;
    without a message it is 0 tall, since Kivy sizes an empty text 0 whatever its padding, and the box around it follows its content;
    `tests/test_text_size.py` shows each message at 100 % and 150 %, since its box check passes a text already cut at 100 %;
    a row of a wrapping label beside fixed-height controls is as tall as the label, at least its old height, with the controls centred (`fit_row_to_text(row, label, min_height)`: Settings' switch rows, Marker Hotkey, History's list heading);
    a name that would be cut at its width wraps instead, the box growing with it: the Session header's headset and state, the session detail's and the saved card's titles, Try another threshold's lines, History's totals heading, the stats bar's metric name;
  - a box sized for its text takes `F.box(n)` (a plain `dp(n) * F.SCALE`, up to a cap when its text is capped) and re-reads it in an `F.add_listener`:
    the band table's rows and columns, the 14-day chart's margins and label boxes, the saved card's notes field, the Session screen's status line;
    a button whose text changes as well sizes itself to it (`hugs=True`: as wide as its text and icon on one line, at least `S.TOUCH`; the saved card's Delete session and OK);
  - a `StyledButton` fits its sides to its text (`_fit_padding`):
    `S.BTN_PAD` (12 dp) when its text (or icon) fits on one line, narrower down to `S.BTN_PAD_NARROW` (2 dp) when the button is too narrow for it, leaving 2 dp spare,
    and wider when an icon stands beside a centred text, so the two stay together in the middle of a wide button (a row across the screen, `fills_box=True`, keeps its icon at the left, in one column with the rows under it);
    it is measured (`text_width`) once per text, icon, size and weight, and `set_icon` swaps the glyph before `icon` changes, so the sides fit the glyph shown.
    At a larger text size a text too wide for its button on one line is drawn smaller, never under its Normal size (`_fit_font`): a second line wouldn't fit a box at the touch floor.
    What lays buttons out in rows asks `natural_width()` or `fits_on_one_line(width)`, which measure the full size whatever is drawn now.
    A button whose text wraps (`grows=True`: as tall as its text, at least its `height`) keeps 12 dp sides, since narrower sides only keep a text on one line.
    Fixed 12 dp sides would leave a 40 dp button 16 dp: History's Weeks / Days and the length presets would wrap, an icon-only `FoldChevron` would crop its glyph.
    A text measured with nothing spare wraps on the phone, whose whole pixels round differently.
    `padding=` fixes the sides instead;
  - a text's size is measured by `text_width` (on one line) and `text_height` (wrapped at a width), one `CoreLabel` render each: the Session header reserves the height of its tallest state name so.
  - a rounded outline (a text field's edge, the modal panel's border, the switch, the press ring) is `theme.outline`:
    a closed `Line` through `rounded_outline`'s points, never Kivy's `rounded_rectangle` (`tests/test_modal_style.py`), which ends each corner a step short and leaves a side a fraction of a pixel out of level, shaded in two tones on a phone;
    its stroke comes from `theme.stroke(px)`: a `Line` strokes twice its `width`, and Kivy draws width 1.0 as a 1 px line unless `force_custom_drawing_method` is set.
  - where the box can't grow with its text (a fixed strip of columns, a status line), the text is `F.capped(size)`: it follows the text size up to `F.CAPPED_MAX` (120 %), or a cap of its own.
    Capped: the Session screen's status line (its headset and state names wrap in their thirds, the header as tall as the headset's name or the tallest state name, so a state change moves nothing) and timer length (the bottom bar's width is fixed: grown to 150 %, "105m" would squeeze Start onto two lines on the phone);
    its stats bar's values ("59m 59s" in a third of a 360 dp phone) and Live / Avg switch; History's Weeks / Days, so the longer word isn't drawn smaller than the other; a program's segment row and its header.
    Everything else grows to 150 %.
    A cap is added only where a test fails without it.

  `test_no_text_outgrows_a_box_at_the_largest_size_that_it_fits_at_normal` builds the main screens at both sizes in a 360 dp frame and fails on any text that fits its box at the normal size and not at the largest:
  the Session screen, with no timer and a 105 min one, and its saved card; History in both views, with a day picked; every Settings section, a program's segments, a filled profile list and the locked-screen row; the session detail; the bottom nav; the crash and diagnostic dialogs.
  It measures the text, not the label's texture, which is exactly the box when the text area is pinned to it (and cut).
  A line has room above and below its letters, so a box up to 0.3 em shorter passes while every row of them is drawn (`_ink_rows`; the allowance alone passed the bottom tabs and a "Sep" without its p's tail); a pinned label must also fit 1 dp narrower, since a text with nothing spare wraps at another density.
  A text field must hold its text or hint (wrapped when multi-line, from the top down, so no room is allowed).
  A label also mustn't reach past its parent (a chart's axis label).
  `test_no_text_is_cut_at_the_largest_size_that_is_whole_at_normal` fails on a text cut to its width at the largest size and not at the normal, by Kivy's `shorten` or by `fit_to_width`'s ellipsis,
  but for `CUT_AT_LARGEST` in `tests/_design_inventory.py`: a History row's stats line in select mode (the rows are recycled at one height, the score curve and the checkbox beside it; the session detail shows it whole) and the label filter's button (its width capped; its list shows the name whole).
  `test_the_timer_pill_holds_every_timer_on_one_line` checks every length from 1 to 120 min, no timer and a program's P, at both sizes.
  `test_the_largest_size_also_fits_at_a_phones_pixel_density` (slow) runs those two and the narrow-button test again in a process at 2.75 px per dp, the test phone's:
  a text that just fits at 1 px per dp can wrap there (History's Weeks, the 14-day chart's "100", the stat titles).
  `test_a_screen_switched_to_a_size_is_laid_out_as_one_built_at_it` builds each screen at the normal size, switches to the largest, and compares every widget's text, font and size with the same screen built at the largest:
  switched before a state is reached (a Settings section opened while its content was detached) and, in its slow variant, while it is shown.

## Widgets

- **A control is at least `S.TOUCH` (48 dp) each way** (rule 3 of [ui-design](ui-design.md), Android's touch target), held by the control's class, not at its call sites:
  `theme.TouchTarget` is mixed in ahead of the Kivy class of `StyledButton`, `ThemedTextInput`, `ThemedCheckBox`, `TouchSlider` (Kivy's `Slider`), the bottom nav's tabs and the band table's headers.
  A size given by hand is raised to the floor; a hint's share holds it through `size_hint_min`, which a Kivy layout honours only along its own direction, so a row of controls is itself made `S.TOUCH` tall.
  `test_a_control_is_inside_its_row` (`tests/test_design_rules.py`) fails on a control drawn past its row's box, which a row shorter than its controls leaves.
  Neighbouring controls are `S.GAP` (8 dp) apart: a row's or a list's spacing, an accordion section's padding from its headers, the gap a fixed row's height counts (the History select bar's height `_BAR_GAP`); `test_neighbouring_controls_leave_room_for_a_finger` measures it.
- **`ThemedCheckBox`** (`widgets/check_box.py`) is every on/off option and radio button, drawn from `C`:
  alone it is a switch, Android's control for an option (a `SELECTED` track with its knob at the right when on, a `TEXT_SECONDARY` outline with the knob at the left when off);
  in a group it is a radio button (a ring, filled with a dot when picked), so the shape tells the state and the colour only repeats it.
  `settings_sections.common.checkbox_row(text)` is the row of one with its label; Kivy's checkbox images were near invisible on the light themes' cards.
- **One press is one action, however many fingers it took** (`PressBehavior`, #195): the last finger to land acts as it lifts, the others do nothing.
  Four controls handle their own touches and keep the rule themselves (#198): Create in `UserPickerForm`, a day in History's charts and a row of its list ([history](history.md#swiping-a-row)) act on the last finger too;
  a `ThemedCheckBox` changes on the press, so it ignores a finger that lands while another is on it.
  A ScrollView hands a finger to its controls only as it lifts when another rests on the page, after that one's press has acted, and may hand over one lift twice:
  `touch_utils.down_together` compares when they landed and lifted, and `part_of_press` is it for a control that acts on the press.
  Those times are the wall clock's: a lift still ahead of now is from before the clock was set back, and holds no later press off.
  A control its own press builds anew passes its `last_touch` on (the band table's headers).
  `tests/test_touch_target.py` holds it for every control that isn't a `StyledButton`, on and off a scrolling page; a test's finger is `tests/_app.Finger`, whose lift is stamped as the phone's is.
- **A widget that draws and keeps child widgets draws in `canvas.before` and clears only that**: Kivy draws a child within its parent's `canvas` (`add_widget`),
  so a `canvas.clear()` leaves the children in place but draws none of them.
  `StyledButton`, `BottomNav` and History's charts ([history](history.md)) redraw so.
- **Icons** (`app/assets/fonts/materialdesignicons-webfont.ttf`): Material Design Icons font, registered as `'Icons'`; the `ICONS_AVAILABLE` flag allows a graceful fallback if the font is missing.
  An `Icons` constant is named as its glyph is in the font, `-` written `_` (`CHECKBOX_BLANK_OUTLINE`): its code point is typed by hand, and `tests/test_icon_font.py` checks it against the glyph's name in the font.
- **App icons** (`app/assets/icons/`): Generated EEG brainwave icon (512/192/128/48 PNG + ICO + ICNS), presplash for Android.
- **Shared widgets** (`widgets/`): `UserPickerForm` (the first-run popup and Settings → User profile): the existing profiles filtered by the name typed (`_ProfileList`), a name input, and under it what is wrong with the name (`_NamePrompt`: too short, or taken, with an inline "Use existing" / "Change name" choice; it holds the profile it offers, dropped whenever it hides).
  Its handlers are hooks (`on_create`, `on_pick`, `on_count`, `on_delete`): unwired, a row shows no session count and no delete button.
  `ChoiceToggle` (`widgets/choice_toggle.py`) is a switch whose every position shows what it picks: one tinted track with a button per choice, the chosen one filled and bold, the others bare in the text colour, so they read on a card as on the screen;
  every switch between views or modes uses it, each with its own button size: the Session screen's Metrics / EEG signal and its stats bar's Live / Avg, History's Weeks / Days,
  the session detail's Metrics / EEG signal / Band power and its band breakdown's Detailed / Grouped, the Timer / Program of the picker beside Start, Settings › Threshold and metric's formula Slot and Settings › Display's theme.
  `ProfileBadge` (`widgets/profile_badge.py`) is the active profile's initial in a circle at a screen's top right;
  its button's circle is painted 32 dp in a 48 dp touch box, and the badge takes only the 32 dp in its row: the box reaches into the page's margin and over the row's gap, since 48 dp taken from the Session header broke its names mid-word on a narrow phone;
  with no profile it holds no button, and it stands in a screen's top row (`top_row`; `title_row` when the row starts with the screen's title, growing with it).
  A profile's colour is fixed across themes: Tableau 10's hues without its red (the app's recording and danger) and grey, each at luminance 0.15, where a white letter reads 4.5:1 on it and it reads 3:1 on every theme's background;
  a hue lightened or darkened per theme to read on it (`with_contrast`) would drift, the pink into the app's red on a light theme.
  `LoadingOverlay` (`widgets/loading_overlay.py`) is the app-global modal spinner (status + animated dots on the theme's `ModalPanel` over a dim);
  `_build_screens` mounts it above the app root (a `FloatLayout`) and hands it to the flow that shows it (`HistoryFlow`'s `loading`), which calls `show(text, delay=0.0)`/`hide()`.
  With a `delay` it takes taps at once and paints only once the delay has passed, so a job that ends sooner never flashes it.
  The Session screen's connection overlay is one with Cancel under the dots, and once the connection failed Retry, with Try a demo session when no headset was found (`ConnectOverlay`, `session_sections/connect_overlay.py`): its buttons take their taps, the rest of the screen none.
  It animates via `Clock`, so the caller must move the long work off the main thread or the overlay can't paint.
- All legends are one wrapping `LegendBar` (`app/ui/widgets/legend.py`, a `StackLayout` flow):
  `set_items([(text, rgba)])` sizes each label to its text and wraps to extra rows, so many series (7 metrics, 3 custom formulas, 3 program lines) stay readable instead of overlapping in one row.
  Used by the live metrics/band legends, the diary legend, and the fullscreen legend.
- `_AccordionSection` (`app/ui/widgets/accordion.py`) is its header over its content at full height, with no scroll view of its own: the Settings scroll view is the only one, so a swipe, a mouse drag or the wheel anywhere in Settings scrolls it.
  Kivy gives a touch to the innermost scroll view first, and one exactly as tall as its content keeps the swipe without moving (its `scroll_y` is only updated when the heights differ), so a fold that scrolled by itself stopped Settings from scrolling.
  The section's height follows its children (`minimum_height`), rows added after it opened included (`populate_bt_devices`); folded, its content is detached, not hidden.
  After a tap on a header, `ThemedAccordion.keep_in_view` keeps the header where it was, since Kivy keeps the scroll as a fraction of the page and a long fold opening or closing threw the header off screen;
  an opened fold moves up only as far as its content needs, never its header past the top, once the layout has settled, and the position goes through `effect_y.reset`, as the effect's spring-back would undo a `scroll_y` set beside it.
  A fold whose content is replaced calls `keep_place` right after (Settings › Programs); one opened from another screen, `open_at_top`.
  The profile picker's list, which scrolls past five rows, is a row's spacing taller than its rows for the same reason.
- `ScrollJump` (`app/ui/widgets/scroll_jump.py`) holds a long list's scroll view, Settings' and History's session list, and centres one round arrow button over its bottom (`StyledButton(circle=True)`: the card's fill, an outline and a soft shadow, painted 40 dp in its 48 dp box), there only while the user scrolls:
  it points the way the list is moving, to its top or its end, and goes `LINGER_S` (2 s) after the list rests, faded out over `FADE_S`, then detached; none within a screen of that end, nor for a list that fits.
  Only the user's own move shows it (a finger, its fling, the wheel): a fold that opens or a new list moves the view too.
  It is a `FloatLayout`, which moves no coordinates, so the view's touches arrive as before; the list keeps no room for the button at its end, where there is none.
  A jump glides: it stops the scroll effect where it is (`effect_y.reset`, so a fling still in flight neither fights it nor carries on after it), then eases the effect's `value` to `max` (the top) or `min` (the end) over `GLIDE_S` (0.6 s, `in_out_sine`: eased at both ends) with a Kivy `Animation`;
  it moves through the effect, which a `scroll_y` set beside it would overwrite, and `ScrollJump.stop` ends it where it is: on a touch anywhere on the list, and in `SessionList.show`, whose new list starts from the top.
  The button is chrome, a fixed `S.TOUCH` (48 dp) with an `F.glyph` arrow (`Icons.ARROW_UP` / `ARROW_DOWN`; Roboto has no arrows), so it keeps its size at any text size.
- `LabelPicker` (`widgets/label_picker.py`) is the label list in a scroll popup (`make_scroll_popup`): a row per `PickerRow`, its mark a glyph (`Icons.CHECK` for all, `Icons.MINUS` for some), a label's row, where labels are put on sessions, with a pencil (an inline `rows.RenameRow` under it) and a bin;
  optionally a new-label input with Add, and Done (`cancel_button`). What a tap, rename, delete, new name or closing does is its caller's, through its hooks; `show(rows)` updates the rows in place while their labels are the same, and rebuilds them otherwise.
  A row's name is a `StyledButton` with `halign="left"`, `icon_slot=True` (the icon's 26 dp kept while it shows no glyph, so a mark that comes and goes moves no text) and `grows=True`.
  `theme.fit_to_width(text, size, width)` cuts a text that doesn't fit to the width with an ellipsis (a label's chip, History's Label button).
- `theme.CenteredTextInput`: a `ThemedTextInput` with `halign="center"` (native Kivy 2.3) and vertical centring by padding (`_recenter` sets `padding[1]`/`padding[3]` to `(height - line_height) / 2` on each resize, since Kivy has no `valign`).
  All single-line inputs use it; the two multi-line fields (diary notes, the end card's quick notes) are plain `ThemedTextInput`s.
  Tab moves on to the next field instead of typing a tab.
  `max_length=n` stops it at n characters while typing or pasting (`input_filter`), as in `rows.RenameRow` and the label list's New label.
- **Hooks** (`app/ui/hooks.py`): a handler the app plugs into a widget is a `Hook` declared on the widget's class (`on_test_audio = Hook()`; a query takes a default: `device_state = Hook(default=(None, None))`), and the widget calls it directly:
  unset, or set to None, it does nothing and returns its default, so no call needs a None guard.
  The app plugs handlers in with `wire(widget, on_x=handler, …)`, one call per widget, which raises at once on a name that isn't a hook: a misspelt wiring fails at `build()` instead of never firing.
  `is_wired(widget, name)` serves a call whose behaviour depends on a handler being there: a fullscreen graph's list offers a change of its lines only when its graph's own does.
  A default must be immutable, since every widget of the class shares it; `Hook` refuses a list, dict or set.
  A hook named `on_<property>` on a Kivy widget would be called by Kivy on every change of that property, and one named after a registered event (`on_touch_down`) on every dispatch of it;
  `tests/test_hooks.py` fails on either, inherited ones included.
  A widget that forwards to a hook of its own child wraps the call in a lambda, since reading a hook returns the handler wired at that moment.
  So a hook is called when it fires, never read as a value while its widget is built, before `wire()` (the label list's bin kept the no-op so);
  `tests/test_hooks.py` fails on such a read in `app/`, unless `is_wired` guards it: through `self`, a class's hooks, inherited ones too; through another object, a hook name that is no method or plain attribute anywhere, since an AST can't tell an object's type.
  Not hooks: the graph's glyph setters (`set_expand_callback`, `set_series_picker_callback`, `set_fit_callback`), where setting a handler shows the glyph and None hides it;
  and callbacks passed to a constructor (`WhatIfPanel`, `BandTotalsView`).

## Modals

- **One modal style, in the active theme.** Every popup is a `ThemedPopup` (a `Popup` subclass, so `isinstance(w, Popup)` checks hold):
  Kivy's always-dark 9-patch chrome is turned off (`background=""`, transparent `background_color`);
  `paint_panel` draws the window behind Popup's kv frame (the screen colour `C.BG`, rounded, with a `C.BORDER` edge) over a `C.BG_OVERLAY` dim, with a bold centred `C.TEXT` title (`F.H3`) and a thin `C.BORDER` separator;
  body text is `C.TEXT` and rows/cards keep their `BG_CARD`, so a modal reads like a small screen.
  The in-screen modal cards (the session-end card, the connection overlay and the `LoadingOverlay`) are a `ModalPanel` (the same `paint_panel`, title and separator) on a `ModalScrim`:
  the `C.BG_OVERLAY` dim, which like a popup's overlay keeps taps from reaching the screen behind (Start/Stop/Mark under the end card or the connection card).
  The end card is as tall as its content when that fits and otherwise the space there is, scrolling the rest (centred, a taller card would push OK off screen);
  in two columns, 260 dp with its margin, it fits the ~314 dp a 360 dp landscape phone has above the bottom nav (`test_the_session_end_card_fits_a_landscape_phone_above_the_bottom_bar`).
  The connection card attaches Retry and Try a demo session only on failure (a hidden one leaves a blank slot).
  A toast is `C.TEXT` on `paint_panel`, centred; one wider than the window less its `S.PAGE_PAD` margins wraps within them.
  Text wraps at spaces, so a path would break anywhere: a message puts the file's name on a line of its own (`formatting.format_path`),
  and a toast whose longest word is wider than the window at the text size in use is drawn smaller, down to the Normal size, if that keeps the word whole.
  It stays whole for the time it takes to read, 0.05 s a character and at least 1.6 s, from the first frame it is drawn in, then fades in 0.4 s:
  a Kivy timer counts from the start of the frame that set it, so the toast's is set a frame later, else the work of the handler that raised it (a profile switch's redraw at another text size) used its time up before it showed (`tests/test_toast.py`).
  With `undo=` it carries an Undo button for 8 s at least, above the Session screen's row of buttons whichever screen is up:
  it takes the taps on its own panel, and one meant for Start or Stop must not land there.
  There is one at a time, and a profile's load drops it (`drop_undo_toast`), as its Undo is for the profile left.
  The diagnostic dialog (`CrashDialog`) is one object per report (its text, the app, whether it is fatal), its widgets made from a `_Makers` record: the themed widgets;
  if that raises (the crash may be in the theme layer), stock Kivy ones (`_plain_makers`, the one `# plain-ok:` exception to the popup-import guardrail).
  The class keeps the open dialog (`_shown`): its Copy and its way out are its methods, which Kivy holds weakly;
  if both fail it resets `in_dialog`, so later reports aren't dropped as re-entrant.
  Every Cancel/Close is `cancel_button()` (`C.TEXT_SECONDARY` on `C.BG_CARD`).
  Every popup's buttons are one row (`button_row(dismiss, *actions)`): the way out on the left, the action on the right.
  A file chooser's popup is `file_dialog(title, chooser, action, *rows)`, that row under it.
  A `ThemedPopup` with `size_hint=(w, None)` and no `height` is as tall as its content, capped at `POPUP_MAX_HEIGHT`, the cap `make_scroll_popup` takes too (a fixed `size_hint` height leaves a half-empty panel);
  list pickers go through `make_scroll_popup`, messages through `make_message_popup`.
  `ThemedTextInput` defaults to the theme's input colours, on a flat fill (Kivy's images drew a grey gradient) with its text 8 dp inside a 1 dp edge in `TEXT_MUTED`, 2 dp in `SELECTED` while it has the focus (`_draw_edge`, a `theme.outline`), both drawn 40 dp tall as a button is (`painted_inset`);
  the fill takes the place of Kivy's in its canvas inside a group of its own, since a shape put in a canvas by `insert()` gets no texture binding and draws with the last texture bound (a button's text showed in the field): the input fill is within 1.1:1 of every surface, so the edge shows where the field is (over 3:1, WCAG's floor for a control's boundary).
  `ThemedFileChooser` draws its entries and column headers in the theme's text colours and tints a selected entry from `C.SELECTED`:
  Kivy draws white names, unreadable on a light panel, and a fixed grey selection that puts a selected name dark on dark; its labels are Kivy's own, which keep the colour they were given, so the chooser paints them again on a theme change (`_paint`).
  The size column is as wide as its text (Kivy's fixed 100 px wrapped "14 MB" on a dense screen).
  `tests/test_modal_style.py` opens each kind of modal in all four themes:
  it checks every visible label against the surface it is drawn on (its button, card, input or the panel) for 3:1 and that each is drawn with `paint_panel`;
  it fails on an import from `kivy.uix.popup`/`kivy.uix.filechooser` anywhere in `app/` outside `widgets/popups.py`.
- `popups.make_message_popup` is the one message modal, built on `make_scroll_popup`.
  It serves `popups.info_popup`, the locked-screen alert (its phone-settings buttons as `rows` under the text) and `popups.confirm_popup`, the one confirm:
  every delete's confirm and the app context's `confirm` (program save-overwrite / load / delete, a saved formula's delete, Restore, Stop, the end card's Delete).
  The message label is measured wrapped (`text_size` + `texture_update`) so the popup sizes to it, capped at 85% of the window and scrolling beyond:
  a label with `text_size` bound to a fixed-height popup makes Kivy silently drop the lines that don't fit.
  Body text is `C.TEXT` on the modal panel (see **One modal style**).
