# UI design rules

The rules a screen change follows, and how a UI review judges a screen.
They restate the platform-neutral part of Apple's [Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/) (HIG), by the review method of [apple-design-skill](https://github.com/dickwu/apple-design-skill) (MIT), for this app:
Android first, also Linux, Windows and macOS, drawn by Kivy.
Apple's own conventions are not adopted: Liquid Glass and blur, SF Symbols, the menu bar, title case, and the rule against an app's own appearance switch (the app keeps its four themes).
How the theme, the widgets and the modals work is in [ui-theme.md](ui-theme.md); this file says what they must achieve.

Each rule has its check: a test where one holds it, a review otherwise.
A rule a test can hold gets the test when the code first meets it, so a rule only a review holds is temporary.
[The rules' tests](#the-rules-tests) says what the tests of rules 2, 3 and 20 read and what they leave to a review.

## The app's thesis

The app does one thing: it helps a meditator hold attention while EEG measures it, by a sound that follows the score.
The live score line, its threshold and the sound are the signature; every other element stays quiet around them.

## Principles: the first filter

A screen that breaks a principle has a bigger problem than any single rule below.
They are Apple's eight ([design principles](https://developer.apple.com/design/human-interface-guidelines/design-principles)), each as the question a review asks:

| Principle | The question |
|---|---|
| Purpose | What is this screen for, and does every element serve it? |
| Agency | Can the user explore, skip, and recover from a mistake? |
| Responsibility | Are data use, permissions and what an action does plain to see? |
| Familiarity | Do the patterns match the phone's, and the app's own elsewhere? |
| Flexibility | Does it hold at every text size, theme, orientation and width? |
| Simplicity | Has every element earned its place? |
| Craft | Spacing, alignment, wording, motion: is it finished? |
| Delight | Is there a feeling here, the right one for a calm practice? Not decoration. |

## Rules

### Accessibility: a failure is Critical

1. Text sizes come from `theme.F`, and every screen holds at the Larger text size and the phone's density.
   *Check:* `tests/test_text_size.py`.
2. Text reaches 4.5:1 contrast on the surface it is drawn on;
   text of 18 dp up at the Normal size, bold text and glyphs reach 3:1, in all four themes: the HIG's table ([accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility), [color](https://developer.apple.com/design/human-interface-guidelines/color)), which holds bold text of any size to 3:1 where WCAG's level AA asks 4.5:1 under 14 pt.
   The ratio is computed from the colours drawn (WCAG's formula, as `readable_fg` and `with_contrast` compute it), never estimated from a screenshot.
   A disabled control's text is not held to a ratio, as WCAG holds none.
   A graph's lines stay told apart once drawn to read: any two at least 10 apart in CIEDE2000 in every theme, past the scale's "perceptible at a glance" (2 to 10), since a light theme's darker lines bring hues together.
   *Check:* `tests/test_design_rules.py`, each text against the fill drawn under it, and each pair of a graph's lines.
3. A control is at least 48 dp in each direction, Android's minimum touch target (the HIG's default for a phone is 44 pt and its minimum 28 pt), and neighbouring controls leave room for a finger between them: 8 dp, Material's spacing for touch targets.
   The 48 dp is the box a finger hits; the shape drawn in it may be smaller, as Material's 40 dp buttons sit in 48 dp targets: a button or a text field is drawn 40 dp tall, 4 dp in from its box's top and bottom (`theme.painted_inset`), so a row of controls reads lighter than its touch boxes and shares one top and bottom.
   The options of one choice may touch, as Material's segmented buttons, navigation bar and lists do, since a wrong one is undone by the next tap: a toggle's segments, a row of presets, the bottom tabs, the Settings sections (one open at a time), the radio buttons of one group.
   *Check:* `tests/test_design_rules.py`, in dp, for the size and the room, a graph's buttons too.
4. Nothing is said by colour alone: a state shown in colour also has a word or a shape, and the feedback sound has a visual double (the Shamatha badge, the line's colour).
   *Check:* review.
5. Motion is brief and never the only carrier of a meaning.
   *Check:* review.

### Conventions: usually High

6. The bottom tabs navigate and never act; none is hidden or disabled, and the current one is marked ([tab bars](https://developer.apple.com/design/human-interface-guidelines/tab-bars)).
7. The back key goes back one step and closes a popup before it leaves a screen (`Navigation`).
8. A popup holds one short task, says what it is for in its title, and has an obvious way out (`cancel_button()`, the back key); one popup at a time ([modality](https://developer.apple.com/design/human-interface-guidelines/modality)).
9. The view's own actions sit on it; its main action is the prominent one; a destructive action looks destructive and is never the default.
   *Check for 6–9:* review; one filled action in a view: `tests/test_design_rules.py`.

### Visual: High or Medium

10. One colour, one meaning ([color](https://developer.apple.com/design/human-interface-guidelines/color)):
    action colours (go, stop, delete, neutral) and status colours (on target, distracted, sinking, warning, connection) are separate roles in `C`, and a status never borrows an action's colour.
    *Check:* each `C` role names one meaning; which buttons are red: `tests/test_design_rules.py` on a screen, `tests/test_modal_style.py` in a confirmation; review per screen.
11. Hierarchy comes from size and weight (`F` roles), not from more colours; details unfold on demand (folds) rather than crowd a screen.
12. Boldness is spent in one place, the thesis above; a review asks what one element could go without loss.
13. Icons come from one set (MDI `Icons`) at one weight, matched to the text beside them.
    *Check for 11–13:* review.

### Interaction: usually Medium

14. Feedback lives in the interface: an inline status or a toast (`_toast`), not a popup ([feedback](https://developer.apple.com/design/human-interface-guidelines/feedback)).
    *Check:* every message popup (`make_message_popup`, `info_popup`, `ctx.info`) is a problem the user has to act on.
15. A confirmation is for an uncommon action that can't be undone, with Cancel; a common one is undone instead, from the toast that reports it ([alerts](https://developer.apple.com/design/human-interface-guidelines/alerts)).
    Stop is the one common action that keeps its confirmation: undoing it would reopen an ended run, and every ending saves through one path ([session](session.md#persistence)).
    *Check:* every confirmation (`confirm_popup`, `ctx.confirm`, a `choice_popup` that confirms) is for an action with no undo.
16. No popup at startup but the profile picker, which the app can't be used without (`ProfileGate`);
    a permission or a system setting is asked for at the first use of what needs it, saying why ([onboarding](https://developer.apple.com/design/human-interface-guidelines/onboarding), [alerts](https://developer.apple.com/design/human-interface-guidelines/alerts)).
    A new profile's first use of Bluetooth is the search for its headset, right after it is made: a card says why before Android asks.
    *Check:* `tests/test_power_exemption.py` for the locked-screen alert, `tests/test_profile_headset.py` for the Bluetooth card; review of the first start and of every Start.
17. An option a task needs lives on the task's screen; Settings holds the general, rarely changed ones ([settings](https://developer.apple.com/design/human-interface-guidelines/settings)).
    What has its control there has no second one in Settings, unless it is a profile's standing value (the threshold).
    A new section of Settings goes into the group of what the user is doing (practising, setting the headset up, changing how the app looks, keeping profiles and data, looking for help);
    the groups, and the sections in each, run from what is changed most often to least.
    An option goes into the section a user would look in before a section is made for it: the theme is in Display.
    *Check:* what is set before or during most sessions (the duration, the threshold) has a control on the Session screen; the order, `tests/test_settings_by_build.py`.
18. Something shows at once while content loads, and the rest of the app stays usable ([loading](https://developer.apple.com/design/human-interface-guidelines/loading)).
    *Check:* review.

### Writing: usually Medium

19. A label says what happens, and an action keeps its name through its flow ([writing](https://developer.apple.com/design/human-interface-guidelines/writing)).
20. Sentence case for buttons, titles, section names, field labels and list entries: the phone's convention, applied everywhere.
    A capital inside a text is a name's (MindWave, Shamatha, a month) or an acronym's (EEG).
    *Check:* `tests/test_design_rules.py` for every one-line text; review for a message's or a help paragraph's sentences.
21. An error says what went wrong and what to do next, in the app's voice, without apology.
22. An empty screen says what to do next and offers the action.
23. Names come from what the user sees and controls, not from how the app is built; the tone is calm and never scolds (a mind-state label describes, it doesn't judge).
    *Check for 19, 21–23:* review; an exported file's name also says whose it is and when (`file_names.file_name`).

### Help and charts: usually Medium

24. The app teaches through use: a tip beside the control it explains, one or two sentences, shown until the user has done that thing, one tip at a time, never again once dismissed;
    the help holds the details (how: [Tips](live-session-and-settings.md#tips);
    why: [onboarding](https://developer.apple.com/design/human-interface-guidelines/onboarding), [offering help](https://developer.apple.com/design/human-interface-guidelines/offering-help)).
25. A chart the user hasn't seen before is taught on first use ([charting data](https://developer.apple.com/design/human-interface-guidelines/charting-data)); its title says what it shows and holds nothing that changes: a number goes to a place of its own on the screen.
26. Charts of the same data look alike on every screen: colours, axes, the threshold line.
    *Check for 24–26:* `tests/test_tips.py` for when a tip shows; review for the rest.

## Reviewing a screen

1. State the screen's one job in a sentence; a screen with none is the first finding.
2. Work from screenshots at the phone's size in all four themes, at Normal and Larger text ([`scene_review.py`](../../tools/VIDEO.md#review-screenshots) takes them), and from values: contrast from the palette, sizes in dp.
3. Go through the groups above in order: accessibility, conventions, visual, interaction, writing, help and charts.
4. Each finding gives what is wrong with its numbers, the rule it breaks (its number here, or the HIG page quoted), or says it is judgment, and the fix in this app's terms: the `C` or `F` role, the widget, the [shared path](shared-paths.md).
5. Severity:
   **Critical**, an accessibility failure (text under rule 2's contrast included), a screen unusable at some size or theme, or a convention broken so it confuses;
   **High**, real friction, readability that meets rule 2 but is weak, a screen foreign to the phone;
   **Medium**, a weaker pattern or an inconsistency; **Low**, polish.
6. Fix in this order: accessibility, conventions, visual and interaction, then polish.
7. Ask what could be removed, and say so when nothing can; a strong screen gets a short review.

## The rules' tests

`tests/test_design_rules.py` holds rules 2, 3, 9 (one filled action), 10 (red) and 20 on the views `tests/_views.py` builds, the ones `tests/test_text_size.py` walks:
the Session, History, Settings and session detail screens in their states, the bottom tabs, the crash and diagnostic dialogs, the label list, a program's page, its segment's dialog, both sides of the picker beside Start, the battery alert, and every other popup.
A dialog is walked at the width it has on a 360 dp phone.
The popups are `tests/_popups.py`'s list, each opened through the flow it belongs to; `tests/test_popup_walk.py` reads every popup's title out of `app/` and fails on one no view shows, so a new popup joins the list in the change that adds it.

- **Contrast** reads each label's colour and the fill drawn under its centre:
  the nearest opaque `Rectangle`, `RoundedRectangle` or `Ellipse` in the canvases of the widgets it is in, a translucent one blended over what is under it, in each of the four themes.
  A field's text and hint are read against its background colour.
  A text scrolled out of view is measured on what its scroller is on.
  A disabled text is not measured, nor one the user can't see: faded out, or in a box of 1 dp or less.
  The graph's own text, drawn on its canvas with no label, has a test of its own: `test_a_graphs_own_text_reaches_its_floor_on_the_graph_in_every_theme`.
- **Control size** takes a control to be a Kivy button, text field, slider, switch or checkbox, or a widget whose touch handling is the app's own, and its size to be its box;
  a control must also lie inside its row's box, which a row shorter than its controls breaks ([ui-theme](ui-theme.md#widgets)).
  The graph draws its buttons on its canvas, with no widget: `test_a_graphs_tools_are_at_the_touch_floor_and_apart`.
- **Room between controls** measures each pair of controls a finger can reach, the larger of their gaps across and along:
  at any scroll when they scroll together, else as seen now (one scrolled out of view is not measured);
  a control under a surface drawn over it (the end card: a widget that takes touches and holds controls) is not reachable, a control inside another is part of it, and a button floating over a scroller (the jump to a list's end) has what scrolls under it moved by the user.
- **Sentence case** reads every one-line text, a field's hint included.
  Its names are the test's `NAMES`; a new product or proper name is added there.

Each test compares what it finds with its list in `tests/_design_inventory.py`, #182's inventory of what breaks a rule today on those views;
the texts `tests/test_text_size.py` finds outgrowing their box or cut to their width at the largest size are listed there too.
A fix removes its entry, and the test fails until it does; a new violation fails the test, and is fixed, not added.
The lists group violations by what a fix changes: a colour pair, a size in a view, a text.
So a new text in a pair already listed, or a new button of a size already listed in its view, passes until that entry is fixed.

What the tests don't see is a review's:
a popup's states after it opens (a folder browsed to, an error under a field);
a label that colours part of its text with a markup tag, which fails the contrast test until it can read one;
a capital the sentence-case test lets pass: a text with a sentence's end (`.`, `?`, `!`) as a message.
