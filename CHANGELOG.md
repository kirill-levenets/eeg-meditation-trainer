# Changelog

All notable changes to the EEG Meditation Trainer are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **A landing page** (#181), [kirill-levenets.github.io/eeg-meditation-trainer](https://kirill-levenets.github.io/eeg-meditation-trainer/), in English and Ukrainian: what the app does, how it works, a six-minute video tour recorded from the app itself, what you need, the downloads and a privacy policy.
- **Share a session** (#201): on Android, Send… gives it to Telegram, Viber, email or any other app through the phone's share menu, and Save keeps it in Documents, as Export CSV did.
  Share is where Export CSV was, on a session's and a set's page, and Export N in Select mode; a switch leaves the notes, mood and labels out.
- **Delete a session from its row in History** (#210): drag the row to the left and tap the bin under it; the app asks first, as the session's page does, and a set's row asks the set's question.
  A tap or a scroll closes the row again, and the session's page and Select mode still delete as before.
- **Tips for a new profile** (#190): a bubble beside Start, then beside your target on the live graph, the Target you can change and what Start runs, one at a time over the first sessions.
  Got it, or using the control, closes a tip for good; More opens the help on it.
  A profile that already has sessions gets only the last two.
- **Graphs say what they show** (#190): each has a title, "Scores", "EEG signal" or "Band power".
- **All 8 of the headset's bands on the band power graph** (#190), in its line list: Detailed shows the 8, Grouped the 5, and any can be ticked alone.
- **A key, an axis and a title on History's charts** (#190): the calendar's colours from 0 to 100, the Days chart's axis, which goes to 200 when a day is over 100, and what both show, "Average Shamatha".
  Before, such a bar grew out of the chart's top.

### Changed

- **Settings is in groups, what you change most often first** (#211): Practice, Headset, Appearance, Profile and data, Help.
  Threshold is now "Threshold and metric", the theme is in Display, and all of them are closed until you open one.
- **The circle with your profile's letter opens the profiles** (#211), from every screen that has it; before, a tap did nothing.
- **Start is always for your headset, and a demo is one session you ask for** (#209), in place of Use Mock Data, a switch that stayed on until you turned it off, so a session could be recorded on made-up data by accident.
  - With no headset found, Start says so and offers Try a demo session beside Retry; Settings › Device has the same button.
    The next Start looks for the headset again, and a profile that had the switch on is a headset's profile after the update.
  - DEMO stands large behind the lines of a demo session's graphs, live and on its page in History.
  - History lists demo sessions, each row starting with "Demo", but its charts, averages and totals leave them out, so they can be lower than before the update.
    The ones you already have are marked by the name the app gave them; one you renamed, or recorded before sessions got names, stays counted.
  - A set holds demo sessions or a headset's, not both: the update takes the demo ones out of a set that has both.
- **A session's file says what the session was** (#201): the profile, date, name, whether it is a demo (#209), length, metric trained, threshold, mood, labels and notes stand over the recorded data, an empty line between them.
  - Each custom formula the session used has a column under its own name; before, one column held the first slot's formula of today, whatever the session had used.
  - Cyrillic opens right in Excel, and the database's row numbers are gone.
  - A script that read the old file skips the first eleven lines.
  - A set is a ZIP with a file per session, in place of one long CSV.
- **The app's words say what happens, in plain sentence case** (#189): buttons, titles, sections and messages are written one way, and a thing has one name on every screen.
  - "NS Attention" and "NS Meditation" are "NeuroSky attention" and "NeuroSky meditation"; "Audio control metric" is "Metric to train"; History's "Cal" and "14d" are "Weeks" and "Days"; "Combine 3" is "Make a set" and "Ungroup" on a set's page "Ungroup the set".
  - The alerts are named by their sound and what they are for: Bell for sinking, Chime for subtle distraction, Warble for a lost connection.
  - The state "Gross Distraction" on the Session screen is "Distraction", and the help explains all five states: what each means and what sets it. The Ukrainian texts call Sinking "утопання розуму" in place of "занурення".
  - A message that something went wrong says what to do next: a low headset battery, mains noise, no MindWave found, a file that can't be read or written.
  - History's rows give the length and the streak before the metric's name, so a long name costs neither.
  - Settings › Custom formulas says what a custom formula is, what Apply does and what Save does.
  - The first start says Welcome and asks only for a name; with profiles already there it asks to pick one.
- **An exported file's name says whose it is and when** (#189), as `eeg_session_Anna_2026-12-10_07-05.csv`: a session's CSV, a ZIP and each CSV in it, the formulas and a backup.
  It was the session's number in the database; on a computer a second CSV, ZIP or formulas file under the same name now gets a number instead of replacing the first.
- **What Start runs is picked in one place** (#195): the button beside Start says it in words ("Timer, 20 min", or "Program, 25 min" with the program's name) and opens a picker with a Timer side and a Program side.
  A line says what Start runs now and what a pick turns off, the choice in force has a ring and a tick, and each program shows a bar per segment, as wide as its time and as high as its target.
- **Settings › Programs lists your programs, and each has a page of its own** (#195) in place of the Simple | Program switch and the table to load into and save from.
  - Every edit is kept as you make it: the name, a segment's length, metric, target and sounds, and its place in the program.
  - Duplicate makes a copy to try a change on; deleting a program or a segment happens at once, with Undo for 8 seconds.
  - Your programs are all there after the update; one you had changed without saving is kept beside the saved one, as "(edited)", and Start runs what it ran before.
- The timer's end sound moved to Settings › Audio, as the session end sound: a program ends with it too (#195).
- Free is now called No limit (#195).
- **Help is a screen of its own** (#190), from Settings' last row: a list of topics, each on its own page, in place of one long text in a fold.
  Its text wraps at the screen's width at every text size, the Quick start is five steps, and the target and the graphs have topics of their own.
- **Raw EEG is now EEG signal, for checking the headset** (#190): it opens on the last 2 seconds, where single waves show, in place of 10 seconds that filled the graph solid, and its zoom no longer moves the other graphs.
  - The band power under it is on a logarithmic axis, so the weak fast bands show beside the strong slow ones, and its colours read on the light themes.
  - A session's page has the same names: EEG signal (rebuilt from its bands, as its title says) and Band power, which was Frequencies.
- **A colour means one thing** (#188): Start, Stop, OK and Save take the theme's own colour, blue in Dark blue and Light cream, so green there says on target or connected; red text is for what deletes or replaces something saved, and amber is for what is wrong or needs you.
  - Cancel on the connecting card and Close the app after a crash are plain buttons, no longer red like a delete;
  - in Select mode Share, Label and Make a set are alike and Delete is the one in red, in place of four strong fills; Share and Ungroup the set on a session's page are quiet too;
  - in Settings › Custom formulas, Apply and Save of the three slots are alike and quiet, in place of six strong fills;
  - the first Start's battery alert and a taken profile name keep one filled button (Start session, Create): the ones beside it are quiet;
  - an error in a form reads in amber.
- **The threshold is a solid line in a colour of its own, with its value at its end** (#188), on every graph, a program's steps and a changed threshold too, each step's value on it.
  It was faint and dashed, and the score's own value covered its value when the two were close; after a switch of profile it could turn solid.
- **A graph's buttons stand in a strip over it, not on the lines** (#188), drawn from the app's one icon set.
- **A session's page starts with its graph** (#188), taller and right under the numbers; it was the third screen down.
  Band power starts folded, for a profile that had it open too, and shows each band's share without the raw power, a number in no unit.
- **One jump button in a long list** (#188): it shows only while the list scrolls, pointing the way it moves, in place of two that lay over the rows all the time.
- Settings' section titles start at the left, after their chevron (#188).
- **On Android the app says why it needs Bluetooth before Android asks** (#188): a profile created in the welcome window gets a card with Not now, and opening a profile never brings Android's question up by itself.
- **The Session screen shows only the buttons the session can use** (#187): before a session, Start and its length; while it runs, Pause, Stop and Mark; while it is paused, Resume and Stop.
  Before, all five sat in one row, those without a use greyed.
  One is filled at a time, Start or Stop, and Stop is no longer red: it saves the session, after the same question as before.
  A paused session says so: the header reads "Paused", and Resume has the play icon.
- A button's icon stands beside its text in the middle of a wide button (the export's Save), not alone at its left side (#187).
- **What you set for a session is set on the Session screen** (#187):
  - tap **Target** in the stats row to set the threshold, before a session or during it; with no session it shows the next one's;
  - the picker beside Start is the one place for a session's length, with a slider for any length up to 2 hours, in place of Enable Timer and the slider in Settings.
- **A row in History shows how the session went** (#187): a small curve of its score over the threshold, and its average as a number at the end, so sessions compare at a glance.
  - A program, whose segments can use different metrics, shows the share of the time on target instead ("35%"); it showed no number.
  - The row starts with the day and time ("Wed 23 Dec · 07:05"); a name you gave has its own line, and the headset's, the same on every row, is on the session's page.
  - The metric is named only when it isn't Shamatha, and notes take the row's full width.
- **A session is renamed and deleted on its own page** (#187), a set too: History's rows lose the pencil and the bin, and Select mode still deletes several at once.
- **Notes and mood have no Save button** (#187): leaving a session's page or closing the saved card saves them, as it already did.
  An unrated session reads "Not rated" instead of 3 on the slider and 0 in the stats, and the slider's ends say what 1 and 5 mean.
- **Fewer popups** (#187):
  - a backup or an export that worked says so in a short message that names the file, not in a dialog; a longer message stays long enough to read;
  - on Android, the note on what lets a session run with the screen locked comes with the first Start, not with the app's.
- **Dialogs follow one order** (#187): Cancel on the left, the action on the right; the picker beside Start has a Cancel, and a list to pick from (sounds, metrics, formulas) ticks the current choice.
- **Settings keeps to what applies** (#187): Developer tools only in a debug build, Rotate screen and Marker hotkey only on a desktop; Restore database looks as destructive as it is.
- **The diagnostic report is shown first, as plain text, and copied only when you tap Copy** (#187); a crash report too.
  It was copied to the clipboard, with the headset's address and the paired devices, before you saw it.
- The label filter only filters; labels are renamed and deleted in the list that puts them on sessions (#187).
- On a computer, backup and restore start in your Documents folder; the backups saved beside the app's database stay a button away (#187).
- Empty screens say what to do next (#187): History opens the Session screen, the label list asks for a first label, Settings › Device says where to pair a headset.
- **Readable and touchable in every theme and at every text size** (#186):
  - text reaches 4.5:1 contrast on what it is drawn on in all four themes: the muted text, the series' and states' colours (darker on the light themes, so the graph lines are too), the status and link colours, the fields' hints and the graphs' own numbers;
  - every control is at least 48 dp each way, as Android asks: the switches, toggles, presets, sliders, fields, the bottom tabs; the Session screen's stats bar is taller, and its graph shorter at the desktop's default window;
  - controls side by side or one over another are 8 dp apart, so a finger meant for one doesn't land on the other:
    Start and the picker beside it, the select bar, the lists of profiles, headsets, labels, saved formulas and programs, a set's sessions, a section's controls and its heading;
    a choice's options (a toggle's segments, a row of presets, the bottom tabs) still touch;
  - a program's lines on the graph and the third custom formula's have new colours, which stay apart from every other line once the light themes draw them darker;
  - on/off options are switches and the audio metric's choices radio buttons, drawn in the theme's colours instead of Kivy's images, near invisible on the light themes;
  - at the Larger text size, names wrap instead of running over or being cut: the Session header's headset and state, the session detail's and the saved card's titles, History's totals heading, Try another threshold's lines;
  - lighter controls: a button is drawn 40 dp tall within its 48 dp touch area, a view's secondary actions are tinted or plain text, a choice's options sit on one tinted track; text is a step larger (14 dp body) and the page margins 16 dp;
  - nothing moves the Session screen mid-session: a warning (low headset battery, mains noise) lies over the top of the graph and a tap puts it away, and the header holds the longest state name ("Subtle distraction" in two lines) whatever the state;
  - History: Weeks / Days sits beside the period's arrows and both charts are one height, so a switch moves nothing under them; the list's heading goes over its buttons when a word of it wouldn't fit beside them; the select bar takes as many rows as its buttons need;
  - the session detail's Band power and Time at levels are one table style, Detailed / Grouped spans the table, and the three section titles have one weight;
  - every row's delete is one button, a bin on a tinted fill (profiles, saved formulas, the label list);
  - an empty list leaves no blank space (Settings › Device before a scan), and an empty Saved Formulas says what puts one there;
  - text fields are flat with a 1 dp edge in place of Kivy's grey gradient and drawn as tall as a button beside them, and rounded outlines (text fields, dialogs, switches, the press ring) draw in one even shade on a phone; Restore's file list keeps a file's size on one line; an unused formula status takes no room.
- **The Shamatha sign tells the truth** (#186): it lights while the metric the session is scored on holds at or above the target in force, a program segment's included, and reads **On target** when that metric isn't the shamatha score; a pause puts it out.
  It followed the shamatha score against the Settings threshold whatever the session was scored on, and stayed lit through a pause.
- Each release also carries the Android APK as `EEG_Meditation_Trainer_android_arm64.apk`, a name without the version, as the desktop downloads have: the page's Android button links it.

### Fixed

- **A finger that rests on a session's row no longer opens it after a quarter of a second** (#210): the row opens as the finger lifts, so a slow start of a scroll still scrolls the list.
- **On a phone the keyboard no longer covers OK and Delete session while you type a note at a session's end** (#207): the card stands higher on the screen.
  With the phone held sideways, and on a small phone at a larger text size, it still covers them: Android's Back closes the keyboard and brings them back.
- **On a phone a tap on the text field you were typing in opens the keyboard again** (#207) after Back closed it or you came back from another app: it took a tap beside the field first.
- A file name you type is taken as you mean it (#201): "sit 12/10" is saved as "sit 12_10", where an export under it failed and a backup on a computer landed in a new folder "sit 12".
  On a computer a backup named without ".db" gets it, as Restore's list shows no other, and one under a name already there gets a number instead of replacing that file.
- **Programs** (#195):
  - Start could run a program edited but never saved, which the list didn't show: there is one copy now, the one you see;
  - a program can be renamed; it took saving it again under the new name and deleting the old one;
  - a deleted program no longer runs: Start went on with the copy it had loaded;
  - segments can be moved to another place in the program;
  - the last segment no longer offers an end cue, which never played: the session's end sound plays there.
- **The demo's EEG signal runs at the headset's speed** (#190): it had 128 readings a second and not 512, so the graph drew its waves four times too narrow.
- **The EEG signal lies flat while the headset sends nothing** (#190): each half second without data drew one point at the top of the graph and took no time on it.
- **A finished session keeps its own graph** (#198): picking another program or a timer beside Start put the next session's lines on it, one never recorded lying flat at 0; they show once you start, or once the session leaves the screen.
  A formula you apply, change or clear after a session waits for your next timer session too: it drew a flat line, put the new name on the old values, or took the recorded line off.
- **A formula you apply shows in the next session** (#198): its line was hidden again as you went back to the Session screen.
  A line you tick in the series list during a timer session is kept too when the session ends before you close the list.
- **A damaged list of what you typed is no longer lost** (#198): programs, saved formulas, the formulas in use and headset names are read as far as they can be, the damaged data is kept in the app's data, and a message says so.
  Before, the list came up empty and the next save wrote over it, or the profile didn't open; a damaged choice of graph lines or view of a session's bands no longer stops a profile or that page from opening either.
- On a phone, a segment's minutes and target open the number keyboard, not the letters (#198).
- A button pressed with two fingers at once acts once, not once per finger (#195), and so do Create for a new profile, a switch, a day in History's calendar and a row of its list, also when one finger rested on it first (#198).
- At the Larger text size "Start session" in the battery alert and "Close the app" after a crash fit their buttons on a narrow phone (#195).
- **A headset is found after a slow answer to Android's Bluetooth question** (#188): the app went on after two seconds, found nothing and left a new profile on mock data, and Start failed for a headset already saved.
- **A set of two different programs, or of two different formulas from one slot, reads Mixed** (#188): it took the first one's name, and averaged the two formulas' scores as one metric.
  A formula only renamed between its sessions still counts as one.
- At the Larger text size the bottom tabs' names, the calendar's month names and the numbers on a session's page are no longer cut (#188).
- **Restore no longer takes the app's own database for a backup** (#187): on a computer its file list offered the database in use.
- **Notes typed on the saved card no longer replace newer ones** (#187): with the card left open behind another tab, its OK put its older text back over what you had since written on the session's page.
  Opening another tab now saves the card's notes, and the card shows the ones last saved.
- On a computer, exports go to your Documents folder whatever it is called and wherever it was moved (another system language, OneDrive), not to a new folder named "Documents" (#187).
- With Bluetooth off or not allowed, Start said only to pair the headset; it now says to check Bluetooth too (#187).
- **Back closes the diagnostic report** (#187): it put the app in the background, and Esc on a computer closed the app; a crash's report and the message after a Restore stay until answered.
- History's Select buttons all take the text size and theme in use (#187): after a pick of a profile with another text size, some kept the old one and the rest were squeezed beside them.
- **A marker hotkey you set is there again after a restart** (#187), and follows the profile: it was saved, but the app went back to "m".
- Graphs get their room back when the text size goes from a larger one to a smaller one, instead of keeping the larger text's margins (#187).
- The Session tab's icon is the brain it was meant to be, not a box with a left chevron that read as a back button: the icon's code point named another glyph of the icon font.
  Every icon's code point is now checked against the glyph the font names there.

## [1.6.0] - 2026-12-07

### Added

- **Session sets** (#162): several sessions on one History row, such as a sit broken by a reconnect or a morning's short sits; the sessions stay as they are.
  In selection mode **Combine N** makes a set of the ticked sessions, or adds them to a ticked set; a set's row shows its first start, its name or how many sessions it holds, and their metric, average by length, total time and longest streak.
  The label filter and a picked day show a set when any of its sessions passes, and Export N, Label N and Delete N act on its sessions; its bin asks whether to ungroup it or delete its sessions.
  Its detail shows the sessions' totals, Band Power and time at levels over all of them, one graph of them end to end (a dashed line at each join, however long the set), a what-if slider per session, and the sessions, each opened from there (Back returns to the set) or taken out of the set; Export CSV writes them all in one file.
- **The active profile on every screen** (#121): its first letter in a circle of its own colour at the top right of Session, History, Settings and a session's detail.
  A tap on a profile in Settings › User Profile answers with a short message naming it, the current one too.
  Settings gets a title above its sections, and the History and Settings titles' rows grow with a larger text size instead of cutting the title off.
- **Session labels** (#161): sort sessions into groups such as Morning or After coffee, several per session, each profile with its own.
  History's rows show them; **Label**, beside Select above the list, filters the list, the chart and the totals by several labels at once, showing a session with any of them (or with none);
  in selection mode **Label N** puts a label on the chosen sessions or takes it off; a session's detail shows its labels as chips, which change them.
  The label list renames and deletes labels (the sessions stay), and says so when a typed name already exists; a name stops at 40 characters (#169).
  The detail's free-text Tags field is gone, and the tags typed into it became labels, split at the commas.
- **Time at levels in a session's detail** (#160): under Band Power, how long the score the session was scored on stayed in each 10-point band, under 80, 80–89 and so on up to 200 and over, with each band's share of the session; the times add up to its recorded time, give or take rounding.
  It works for every session already saved (one whose custom formula can't be rebuilt says it can't be replayed), and its chevron folds it away for the profile, like Band Power's.
- **A mirrored rainbow for the line you train on** (#159): Settings → Display → Scored line colours → **Mirrored**, the rainbow from violet at 0 to red at 100 and back to violet at 200, so the colour shows how far a value is from 100 and the line's height which side.
- **Jump to the top or the end of a long list** (#125): round arrow buttons at the bottom of Settings and of History's session list, the down arrow near the top, the up arrow near the end, both in between, neither when the list fits on the screen.
  The list glides there in about half a second, easing in and out, and a finger on it stops the glide; each list has room at its end, so its last row scrolls out from under them.
- **A marker before the headset's name on the Session screen** (#147): a grey ring when the headset isn't connected, an amber ring while it connects, a green dot while it is connected (between sessions and while paused too), a red dot while a session records.
  It replaces the `*` and `...` after the name; ring or dot tells the connection apart without its colour.
- **Locked-screen sessions: what the phone needs to allow them** (#104): some phones close apps in the background even with the session's notification showing, as Huawei's power manager does.
  At the first start the app now says what your phone needs and opens the screens: **Battery** (Android's battery optimisation) and, on Huawei and Honor, **App launch** (Manage manually), or **App info** on other makers known for this.
  Nothing changes unless you allow it there; the same buttons are under Settings › Device › Locked-screen sessions.

- **Choose how the line you train on is coloured** (#94):
  Settings → Display → **Scored line colours** draws the line of the metric being trained, on the Session screen and in a session's detail in History, in **Mono** (its own colour) or a gradient by its value:
  **Blue › Red** (as before, the default), **Viridis**, **Plasma**, **Turbo** or **Red › Green**.
  Each profile keeps its own, and it applies at once to every graph.
  The line coloured is now the one the session trains (the metric that drives the feedback: Shamatha, a custom formula, or a program segment's), not always Shamatha, and History colours the metric a session was scored on.
  The gradient now spans the graph's whole 0 to 200 axis (it ran 0 to 100), and every part of it reads at least 3:1 on the current theme: Blue › Red's yellow nearly vanished on the light themes.

### Changed

- **The Android app is built for Android 16 (API 36), as Google Play requires** (#23), and needs Android 7.0 or newer (it ran from 5.0).
  Its native code is aligned for phones with 16 KB memory pages, so Android no longer shows its page-size compatibility warning when the app starts.
  On Android 15 and newer it stays between the status and navigation bars, which those versions would draw over it.
  **It no longer asks for your location**: it reads the headsets already paired and never searches for new ones; on Android 12+ it asks only for Nearby devices.
  It declares no all-files access, and storage access only below Android 10.
  `./build_android.sh play` builds the Google Play bundle, and a signed CI release uploads it beside the APK; the Android version code is pinned in `buildozer.spec`.
- **A session's detail opens at its title**, wherever the last one was left scrolled.
- **History's selection buttons take two rows when one row can't hold their names on one line each**: the four actions over Select all and Cancel.
- **A program session saved before the app recorded each tick's metric colours its scored line by segment in its detail**, from the program it ran, as newer ones do.
- **Message and confirm popups fit their text**: they no longer leave up to a row of blank space under it.
- **The session detail's raw EEG line takes the theme's colour**, as the Session screen's does: it was a fixed blue in every theme.
- **The Session screen's connecting card is laid out as the loading card is** (#140): its message sits right above the dots and Cancel, so the card is shorter.
- **A session goes on recording while "Stop session?" is open**: Cancel loses nothing, and Stop saves up to then; the ticks used to stop while the session's clock ran on, leaving a gap in its data.
  If the timer or a lost signal ends the session meanwhile, the question closes.
- **One writer for a running session** (#128): from its Start to its end, only the session's runner thread changes it; Pause, Resume, Stop, the marker and the threshold are commands it carries out, and every ending (Stop, the timer, lost data, the recording limit, a profile's delete) runs there and saves the session at once.
  Two ticks of one session can no longer run at once, a connect that gives up ends only its own start, and a tick that ran late is no longer followed by an extra one on the same sample.
- **A session runs on what its Start read** (#128): a Settings edit or a profile's reload during a session applies to the next one; only the threshold of a simple session and an edited formula line reach a running session (the alert toggles still apply at once).
  So a timer end sound chosen during a session rings from the next session, and a headset renamed during a session names the next one.
- **The session's parts have one owner** (#128): the session manager, its recorder, the metrics engine, a program, the timer, each tick's checks and the wake lock are built and held by `RunningSession`, which also says what a session is scored on and saved as.
- **The threshold has one owner**: the session manager (the base, and a tick's target); the sound, the scoring, the engine's state and the SHAMATHA pill read it per tick instead of each keeping a copy written by two paths.
- **With several MindWaves paired, Start asks which one** (#99): the app no longer opens Settings › Device at launch or after creating a profile; Settings › Device lists them, and **Start** opens it to pick one, as it did.
  Its "pick one" message now goes once a headset is picked or another profile is chosen, not only once one connects.
  A new profile still starts on Mock Data and leaves it when a MindWave is paired: one is picked for it, and with several **Start** asks which.
  Settings › Device's **Scan** and **Copy Diagnostics** list the paired devices off the main thread, as the other searches do, so a slow Bluetooth listing doesn't hold up the screen;
  a list that lands while you type a headset's name keeps the name field open with what you typed.

- **The Session screen's stats row follows the metric the session is scored on** (#113), as the end-of-session card does.
  LIVE shows its value, the target it is scored against and the current streak; AVG the average, the time on target and the best streak.
  It used to show Shamatha and four fixed values, and its averages were Shamatha's even when a session trained a formula; Avg Med and ≥90 (time with Shamatha at 90 or more) are no longer shown, though ≥90 is still saved.
  In a program it follows each segment, its average the running segment's.
  LIVE and AVG are both shown, the chosen one filled and the other outlined;
  every other switch between views or modes looks the same (Metrics / Raw EEG, Cal / 14d, the session detail's tabs and band breakdown, Settings › Timer's mode, the formula Slot and Theme).
  Distraction, Sinking and the NeuroSky values stay available as graph series.

- **The app starts sooner**: its built-in sounds (rain, bells, chime, the disconnect alert) are generated at the first launch and kept, not at every launch.

### Removed

- **History's All Users view**: no screen could open it since the Profile screen went (#48).
  Settings › User Profile now reads "Current: none" while no profile is active (it said "All Users").
- **`ProfileScreen`, `WizardScreen`, `RawEEGScreen` and the legacy mock headset (`mock_stream.py`)** (#48) — unreachable: the three screens were built and filled at every start but never shown, and nothing imported the old mock.
  Profiles are managed in Settings → User Profile, first run is the profile popup, raw EEG is the Session screen's **Raw EEG** view.
  The user manual and READMEs described a 2-step first-run wizard; they now describe the profile popup and how the headset is picked.

### Fixed

- **Picking a profile with another text size or theme no longer freezes the screen for about a second** (#176): only what is on screen is redrawn at once, and each other screen, folded section or closed dialog as it is next shown.
- **A short message stays up its full two seconds** after an action that keeps the screen busy, such as picking a profile with another text size or theme: it came up already fading.
- **History's empty list says why it is empty** (#169): the day picked, the label filter, both, or no sessions yet; it said "No sessions on this day" even with no day picked.
- **The on-screen keyboard no longer covers the field you type in** (#167): on Android the screen slides up so the field stays above the keyboard, in popups too, such as the label list's field for a new label.
  With Settings › Display › Rotate screen at any angle but 0° the keyboard still covers it: the app then leaves the screen where it is.
- **The Session screen's dashed line, with no session running, is the threshold the next session starts with** (#153): in Program mode it showed the Settings threshold, which a program ignores, until Start moved it to the first segment's target;
  after a program session, once that session left the screen (deleted from its end card), it still showed the program's target in Simple mode, until a new threshold or another profile reset it.
  It now follows a mode switch, a program you load or edit, and every session's end; in Program mode the Threshold slider no longer moves it, nor clears the last session from the screen.
  A finished session still on the screen keeps the line it ran with.
- **A swipe anywhere in Settings scrolls Settings** (#124): one that started inside an open section moved nothing, so with a long section open, on a phone held sideways, Settings couldn't be scrolled at all.
  A long section now makes Settings longer instead of scrolling inside itself; the mouse wheel and a mouse drag on the desktop scroll Settings the same way.
  A section you open or close stays where you tapped it, and one too long for the room below moves up to show its content, its header at the top: opening Help at the bottom of Settings landed at the end of its text.
- **The Session screen's alerts show in full** (#129): at the larger text sizes the stale-data stop showed only "Check headset and battery.", and the recording-limit and power-line warnings, which wrap on a phone's screen, showed only their last line.
  Settings › Device's "Found 2 MindWave devices" prompt and the "already exists" line under a long profile name are no longer cut at the larger text sizes either, and the profile picker's **Use existing** button no longer repeats the name shown above it, which a long name ran out of.
- **A custom formula whose `avg()` window is too large a number to be one (`avg(alpha1, 1e400)`) is refused** with "window size must be 1-600": the app crashed on it.
- **Exports leave nothing behind in the app's storage**: after a session's CSV (on Android) or a selection's ZIP was copied to Documents, its private copy stayed in the app's storage.
- **A session's CSV that couldn't be copied to Documents says so and where it is kept**: the message pointed to a Share button the app doesn't have.
- **A session's CSV exported on Windows has one line break per row**: each row ended in an extra carriage return (Windows' text mode added one to the CSV's own).
- **Settings › Timer's Loaded line names a program once it is saved**: it went on saying "(unsaved)", or the program loaded before, until the next load.
- **The headset's state between sessions** (#147): the Session screen said "[Disconnected]" after every session while the app kept the headset connected, and Settings › Device went on saying "Connected" after the headset was switched off between sessions.
  Both now show the connection as it is, between sessions too.
- **A marker hotkey on a key with no character never placed a marker** (desktop): a key such as F5 or an arrow was picked by its name, but a press was compared by its code; both now name the key the same way.
- **A session whose final save failed stayed "running" on screen**, with the phone kept awake and nothing said (the timer's ending; every later Stop was ignored).
  The failure is now reported, and the session still ends on screen and lets the phone sleep.
- **Exporting sessions to CSV fed their rows into the first custom formula's `avg()`**: a session running meanwhile averaged them in, and each exported session's column began with the previous one's values; an export now computes its column on its own.
- **A custom formula with `avg()` began each session with the last session's values** in its average, for its first ticks; each session now averages only its own.
- **Picking the active profile again during a session changed the session**:
  a program never ended when that profile's timer was off in Settings, as the reload switched the program's timer off;
  and a custom formula with `avg()` started its average over, so the next ticks were scored and sounded on fewer values (so did renaming its slot).
  The reload now sets only Settings › Timer's controls (a session's timer is set at its Start), and a slot given the formula it already runs keeps its averages.
- **Re-picking the active profile during a program session hid the program's own line** on the Session screen's graph, until the session ended; the graph now keeps a running session's series.
- **A program's lines could be saved as the profile's series selection**: tapping a fixed duration while the Session screen previewed a program, or ending a program session after switching Settings › Timer to simple.
- **Unticking Use Mock Data during a mock session saved it as a real-headset session** and left the mock stream running; a mode change is now refused while a session runs, like the scored metric.
  The mode is a held setting now: a profile switch that changed it used to write it back to the database through the checkbox's handler.
- **A Start cancelled just as the headset's first data arrived could leave a session running unseen**, so Restore and a profile switch said a session was in progress.
  Every ending now marks its run ended first, and a tick whose run has ended or been replaced (a Cancel, a Stop, a tick-thread ending, a new Start) changes nothing.
- **Markers vanished from the Session screen's graphs** when a session ended, and when the screen was unlocked during one.
  They stay where they were placed; the session detail in History always had them.
- **A headset that reconnected mid-session still showed as reconnecting until the session ended**, and Settings › Device still showed it connected while the link was down.
  Both now show the link as it is: reconnecting while it is down, connected once it is back.
- **A changed line width was saved only when leaving the app or switching profiles**, so a crash before then lost it.
  It is now saved once the slider settles.
- **A session could end twice while the phone was locked**: with the headset's data gone stale, the stop waited for the unlock while the timer could still end the session, so it was saved and torn down twice;
  at the 3-hour recording limit the stop and its alert repeated on every tick until the unlock.
  Such a check now freezes the session at once (its duration ends there, its sound goes quiet) and saves it once on unlock.
- **A profile with no saved headset used the last profile's** (#99): after a profile switch, Settings › Device showed the other profile's headset as selected and Start connected to it, though nothing saved it to the profile;
  after a restart the same profile had none.
  A profile now gets its own headset or none, and a link to another profile's closes.
  In real mode the app then looks among the paired devices, so with one MindWave paired every profile gets it saved and a restart agrees.
  A profile on Mock Data no longer has a paired MindWave picked for it at launch, which switched it to the real headset.
- **A Start right after launch could be refused** (#99): the launch's search for the headset could end while the session started, then say "Session in progress", or, with several MindWaves paired, open Settings in the middle of the session.
  A search that ends after a session started, a profile switch, a headset pick or a mode change now does nothing.
  A Start whose own search ends after another profile was picked now ends, instead of starting a session for that profile.
- **A failed scroll to Settings › Device was silently swallowed** (#99): when Start opens the section to pick a headset and can't scroll to it, that is now logged.
- **Two connection failures didn't name the headset** (#99): after "Connection to … failed" or "timed out", the Session screen's headset label read "Disconnected"; it now names the headset, as the other failures do.
- **History didn't draw a program session as the Session screen did** (#113):
  its detail showed only the Settings formula slots and your own History series, so a segment that trained a program formula, or a series you hide there, had no line.
  It now shows the program's lines as they were shown live, the formula lines named "Program: <name>", each segment's line coloured as during the session; your History selection is left as it was and comes back for a simple session.
- **Pressing an outlined button hid its label** (#113): a profile's X, or a switch's unchosen side, filled with its own text colour while held; it now keeps its card fill and its border thickens.
- **In a program, the scored line's colours jumped at each segment** (#113): the new segment's line took the gradient over the whole graph and the last segment's lost it.
  Each part of the graph now keeps the colouring of the line its segment trained, live, after a screen lock and in the session's detail in History.
- **Another line could hide the scored line** (#113):
  lines were drawn in a fixed order, and Shamatha, which is computed as the meditation score itself, lay exactly under the Meditation line whenever both showed, as they always do in a program with both.
  The scored line is now drawn over every other line.
- **The timer length or "P" beside Start was hard to read** (#113): it was drawn in the theme's text colour on Start's green, light on light in the dark themes.
  It now takes the colour Start's own text takes, dimmed with it while a session runs.
- **The Session screen's stats row ran its values together at a larger text size** (#113): at Large or Larger on a phone, an average touched the time beside it ("82.41m 00s").
  The row now has three wider slots whose text keeps to them.
- **Settings › User Profile showed old session counts** (#113): a profile's count changed only when profiles were switched, created or deleted.
  It is now read again each time Settings opens and when a session ends, and it counts the sessions History lists, so a running session joins it when it ends.
- **A program segment whose formula couldn't run played maximum noise** (#102):
  **Save** in Settings → Custom Formula stored any text, and a program segment could pick a saved formula that doesn't compile; the segment then drove the feedback, and was scored, on a value that read 0.
  Such a segment now drives and is scored on Shamatha, and a message at the session's start names the formula; a session's detail reads its segments as the session ran them.
  **Save** now refuses a formula that doesn't compile and shows its error.
- **The formulas Export wrote where they couldn't be opened on Android** (#102): Settings → Custom Formula's export went to the app's private storage.
  It now goes to `Documents/EEGMeditation/` (on a computer, `~/Documents/EEGMeditation/`), and a message says where it went, or why it failed.
  Without an active profile, Save and Export now ask for one, as Load and Delete do, instead of a slot's status line reading "No user selected".
- **A formula with an error renamed the slot it was put into** (#102): **Apply**, a tap in **Saved Formulas** or **Choose…** gave the slot the new name, and saved it, while the slot kept running its old formula.
  The slot now stays as it was, and a message says why.
- **A profile whose stored formula had an error ran the last profile's formula in that slot** (#102): switching to it kept the previous profile's formula under its name, and the next save stored it there.
  That slot now loads empty.
- **Saved formulas could share a name** (#102): **Save** added a second formula under a name already in the library.
  Saving under an existing name now asks before overwriting it, as saving a program does.
- **Exporting again on Android named the earlier file** (#102): Android keeps a file already in `Documents/EEGMeditation/` and stores the new one as "name (1)", while the message named the earlier file.
  The message of a session's **Export CSV** and of the formulas' Export now names the file written.
- **The graph's series list kept a formula slot's old name after Choose…** (#102): choosing a saved formula renamed the line and the legend, but its row in the list kept the old name until the list was reopened.
  On a fullscreen graph the legend kept it too; it now follows every rename and every series shown or hidden.
- **The desktop app could hang at startup on Linux** (#118): building its first text field made Kivy test the `xsel` command, which waits with no timeout on its input, or on the window that holds the selection.
  Started from a script or tool that keeps its input open, the app's window stayed blank and never responded; a desktop launcher's start also cleared the text you had selected elsewhere.
  The app now uses the SDL2 clipboard on Linux.
  Ctrl+C and Ctrl+V work as before; middle-click paste into the app's text fields is gone, and selecting text there no longer fills the middle-click selection.
  A copy, such as the crash report, can be pasted only while the app is open, unless the desktop keeps clipboard history; the crash dialog now says to paste before closing it.
- **The crash and diagnostic dialogs cut their message off on a phone or at a larger text size** (#118): the message now takes the height its text needs, and the Copied button no longer ends in an empty box.
- **The in-app help was always in English, partly out of date, and drew its menu paths as empty boxes**:
  Settings › Help & Troubleshooting now shows in Ukrainian on a phone set to Ukrainian (on a computer, when `LANGUAGE` or `LANG` is Ukrainian).
  It now matches the app: the session-length choices, the program editor and its sounds, the "No EEG data received" message, the alerts being off until enabled, the formula variables.
  Its "Settings → Audio" paths drew the arrow as an empty box (the app's font has no arrows); they read "Settings > Audio".
- **The timer sound's Test button stayed on Stop after the sound ended on Android** (#103).
  It reads Test again when the gong ends.
- **A second timer gong could play over the first** (#103): testing the timer sound twice, or a timer ending while a test gong still rang, left the first one playing and holding its player.
  The gong now replays one player from its start, as the alerts do.
- **A session started during Settings › Audio's Test played no feedback** (#103): the session found the test's sound still "playing" and didn't start its own, then the test's end stopped the session's sounds and played its alerts over it.
  Starting a session now ends the test, and the Test is refused while a session runs or is paused (pressed during a paused session, it replaced the session's sounds and Resume played nothing).
- **Settings › Audio's Test could hang the app if the screen locked during it** (#103):
  at its end the test released its players from a background thread, a call that waits on the app's main thread, which Android pauses while the screen is locked.
  The main thread releases them now.
- **Testing the timer sound paused music playing in another app** (#103): every sound took the phone's audio focus for itself, so the timer sound's Test took it from the music app.
  The app now holds the focus while a session's feedback plays (and during Settings › Audio's Test), gives it up while the session is paused and takes it back on Resume.
  The timer's end sound lowers other audio while it rings, and its Test does the same (a session with a feedback sound has already paused it); the alerts play under the session's focus.
- **A custom timer sound the app couldn't play ended a timed session in silence** (#103): the default bell rings instead, and the sound's **Test** in Settings says the file can't be played.
- **A long session's graph slowed the app the longer the session ran** (#104):
  with the Session graph fitted to the whole session, every new point redrew all of it twice a second, about 60 ms per redraw after 10 minutes on a phone and more after that.
  A zoomed-out graph now draws each short run of samples as its lowest and highest point, the runs sized to the line's thickness, so it draws several times fewer points and its cost stops growing with the session;
  every peak and dip is still drawn, within the line's width, and the line no longer shimmers as a fitted graph grows.
  The Raw EEG view and a session's detail in History draw the same way.
  On top of that, a graph whose last redraw was slow waits before drawing new data, so it takes about a tenth of the main thread at most; your own zoom, scroll and series changes still redraw at once.
- **A session with another app in front ran at background priority, and its notification was gone** (#104):
  the session's foreground service ran in a process of its own, so it raised only that process, while the one running the session sat with the apps Android closes first when it needs memory.
  The service now runs in the app's own process, and the session shows its status-bar icon again (on Android 13 and newer, once the app's notifications are allowed in the phone's settings).
- **A saved formula was deleted without asking**: its **X** in Settings → Custom Formula deleted it at once, while a saved program's asks first.
  It asks now too.
- **Picking an existing profile at the first-run popup reset it to mock mode**: a profile without a saved headset came back in mock mode whatever it used before, and a profile named with one letter couldn't be picked at all.
  A picked profile, or one whose name is typed there, now opens exactly as it was saved.
- **A too-short profile name covered the name field with buttons**:
  in Settings → User Profile (and the first-run popup), Create with a one-letter name showed "Name must be at least 2 characters" with the **Use existing** / **Change name** buttons of a duplicate name spilling over the field and Create.
  Only the message shows now.
- **A series changed colour between the Session screen and a session's detail**:
  the detail drew its metrics in colours of its own, which also didn't follow a theme switch, and the live band graph drew the bands in colours slightly off the detail's and the band table's.
  Each series now has one colour everywhere.
- **The Session timer past an hour read 75:00**: it now reads 1:15:00, like the graphs' time axis, which in turn keeps the leading zero under an hour (05:00, was 5:00), as the timer does.
- **The sound pickers had no Cancel**: Settings → Audio's **Feedback sound** and **Reward sound** and the timer's end sound opened a list without the Cancel every other list has; they have it now.
- **Switching profile left the last session on the Session screen**:
  after a session ended, switching to a profile with another threshold blanked the graphs but kept that session's numbers, timer and state, and with the same threshold the whole session stayed;
  its saved card stayed open too.
  A change of profile now empties the Session screen and closes the card, saving its notes first, and tapping AVG no longer brings back the last session's averages.
  Deleting that session in History also clears it from the Session screen, a session that ended while the phone was locked shows its whole session's averages under AVG (they stopped at the lock), and a profile's LIVE/AVG choice now redraws the stats at once.
- **The app froze, black, after unlocking the phone during a program session** ("wait or close"):
  the end cue of a program segment that ended while the screen was locked hung the app, and so did the distraction chime, the sinking bell and the disconnect alert sounding during a lock.
  They play through a lock now, as the timer gong does.
- **A program session was saved under the wrong program's name**: loading or saving another program in Settings during a program session put that program's name on the session in History and on its end card.
  It keeps the name of the program it ran.
- **A program session could overwrite your graph series choice**:
  switching Settings → Timer back to simple during a program session, then closing the Session graph's series picker (or leaving the app), saved the program's lines as your own selection.
  Your choice is kept now.
- **A session kept every raw EEG sample in memory** (#48): a buffer nothing read held each tick's raw sample, its waveform included, until the session ended (up to 3 hours).
  It is gone.
- **Custom sound files can be picked on Android** (#96):
  **Custom file…** (feedback, reward, a program segment's feedback) and the timer's **Browse** opened a file browser at a folder the app can't read, showing only `../`, and tapping it did nothing.
  On Android they now open the system file picker, listing audio files, and the app keeps its own copy of the picked file, so the sound still plays if the original is moved or deleted.
  The timer's end sound is now picked like the feedback sounds, with one button offering **Default bell** or **Custom file…**: it was a path field with a Browse button, and going back to the bell meant erasing the path by hand.

## [1.5.0] - 2026-10-10

### Added

- **Text size** (#76): Settings → Display → **Text size** makes every text in the app larger: **Normal**, **Large** (125 %) or **Larger** (150 %).
  Each profile keeps its own, and it applies at once, as a theme does, to every screen.
  Every screen was checked at Larger on a phone 360 dp wide, at a phone's pixel density:
  rows that hold text grow with it (help and description texts, Settings rows whose label wraps, History's list heading, the band table, the Session saved card's notes field), and the few texts in a box that can't grow stop at 120 % (the Session screen's status line and timer length, its stat titles at 110 %, a program's segment rows).
  History's day heading now reads like the totals beside it ("Fri 9 Oct (3 sessions)", the year only for another year's day).
- **Each band's frequency range in the band power table** (#45):
  a session's **Band Power** table shows each band's range in a small line under its name, as the headset measures it (NeuroSky's ThinkGear protocol):
  Delta 0.5–2.75 Hz, Theta 3.5–6.75, Alpha 1 7.5–9.25, Alpha 2 10–11.75, Beta 1 13–16.75, Beta 2 18–29.75, Gamma 1 31–39.75 and Gamma 2 41–49.75 Hz.
  Grouped, a band shows the span of its two (Alpha 7.5–11.75, Beta 13–29.75, Gamma 31–49.75 Hz); the headset leaves small gaps between them.
  The table and the band graphs now take the bands' names, and how they group, from the same place the headset reading takes their order.
  The chevron right after the table's title folds it away, as **Try another threshold** does; each profile remembers it.
- **Page the History chart back in time** (#44): the chart showed only the last 18 weeks (calendar) or 14 days (bars), so older sessions, or a break longer than two weeks, left it empty.
  Now **‹** and **›** above it, or a sideways swipe on it, move it a whole window back or forward (14 days in the bars, 18 weeks in the calendar), as far back as your first session and up to today;
  the dates between the arrows show the period, and tapping them goes back to today.
  Switching between Calendar and 14-Day keeps the period.
  A day is now picked when the finger lifts, so a swipe that starts on a day doesn't pick it.
- **Tell your headsets apart** (#41):
  every MindWave has the same Bluetooth name, so Settings → Device now fills the row of the headset in use and shows a Bluetooth sign on the one that is connected, and the pencil on each row gives a headset a name of your own (leave it blank to go back to its Bluetooth name).
  The name is the same for every profile on the phone, and it shows wherever the app names the headset: the device status, the Session screen, the connecting messages and the names of new sessions in History.
  The first-run device list shows each headset's address too.
- **Fit the whole session** (#43): the **|↔|** button in the bottom-right corner of every graph shows the whole session at once — a session's three graphs together, or the Session screen's three, which keep up as the session grows;
  tap it again to go back to the window you had.
  It stays on as you open other sessions.
  Past an hour the graphs' time axis reads hours (1:15:00, was 75:00).
- **Try another threshold, in a session's detail** (#50):
  a threshold slider (with −/+ and **Reset**) under the stats shows what Time Above Threshold and Longest Streak would have been at another threshold, recalculated from the session's own recorded data, and the Metrics graph's dashed line moves with it.
  One threshold applies to the whole session; it starts as recorded, a session whose threshold was moved included ("70 › 85").
  A program session gets a slider per segment, each with that segment's own time above threshold and streak, then the whole session's totals (a streak running across a segment boundary counts as one, as it did live).
  View only: nothing is saved.
  The chevron after its title folds it away, remembered per profile.
- **Day, week and month totals in History** (#58):
  a table under the calendar (beside it with the phone held sideways) sums your sessions for today, its week (Monday to Sunday) and its month — or for the day you tap — and for all time:
  total time, time on target (each session against its own target) and the best streak.
  A period without sessions shows "–".
  A chevron next to the History title folds the chart and the totals away, so the session list gets the whole screen (with the phone held sideways it had about one row); each profile remembers it.
- **Delete several sessions at once** (#57): History → **Select** → pick sessions (or **Select all**) → **Delete N**.
  One confirmation states how many sessions and over which days (and how many profiles, in the All Users view);
  they are deleted together in one step, so an error deletes none of them, and the list updates in place;
  a large selection shows "Deleting…" instead of freezing the screen.
  History no longer lists a session that is still running: after its first minute it could show up with that minute's stats, and deleting it there left its data still being written; it appears once it ends.
  Deleting the session whose Session saved card is still open closes the card.
  The History delete confirmation now ignores a Delete tapped while it closes after Cancel (it could delete anyway), and its buttons are in the same order as every other confirmation.
- **Crickets reward sound** (issue #11):
  a new reward-channel source that plays a soft ~0.1 s cricket chirp roughly once every 10 seconds while you hold above the threshold — a gentle "you're doing well / still here" cue instead of a continuous drone.
  The periodicity is baked into a looping ~10 s waveform (mostly silence + one short chirp), so it rides the existing lock-safe volume ramp with no extra timers.
  Settings → Audio → Reward sound → **Crickets**.
  The **Test Audio** button now also previews the reward source first, so you can hear Crickets (or Tone/Custom) before a session.
- **Feedback / reward sound source is now a picker** instead of a row of buttons: tapping **Feedback sound** or **Reward sound (above threshold)** opens a chooser list (Off / Rain / Tone / [Crickets] / Custom file…);
  choosing **Custom file…** opens the file browser directly and the button shows the chosen file.
  Removes the crowded button row and the separate custom-path row.
- **Visible button press feedback** (issue #33):
  pressing any button now raises an edge-visible ring that lingers as it fades on release — the old feedback only darkened the fill *while held*, which a fingertip covers on mobile, so taps on buttons like **Save** felt dead.
  The ring colour tracks the theme (light on dark themes, dark on light) so it stays visible on every palette.
  Saving a Session Program now flashes a green **"Saved"** confirmation on the button, so an overwrite (which doesn't change the list) is no longer silent.
- **Per-user theme.**
  The colour theme is now saved per profile (was one global setting shared by everyone).
  Existing installs keep their current theme; each profile can now choose its own.

### Changed

- **Narrow buttons keep their text on one line**: the timer's duration presets, History's **Cal** / **14d** and a program segment's **End cue** / **Feedback** buttons had wide side padding, so "14d" and "Default" wrapped onto two lines.
- **Graphs reach closer to their edges** (#43): a graph's margins take only what its labels need (they were 48 dp left and 60 dp right whatever the labels), and its buttons — series, full screen and fit — sit inside the plot, in its corners;
  in full screen the close cross takes full screen's corner.
  A drag that starts on a button still scrolls the graph.
- **A session's graphs zoom on their own** (#43): zooming them no longer zooms the Session screen's graphs, so a session viewed hours wide can't make the next live session open hours wide (its zoom is the one remembered).
- **A session's detail opens as soon as you tap it** (#59):
  its title, stats and notes show at once, and you can read and edit the notes while the band power and graphs load (each shows "Loading…" until its data is in, then they fill in one by one), instead of a full-screen spinner until everything was drawn.
  Going back, or opening another session, while one loads never shows the first one's data.
  The session's data is now read once instead of twice, so the graphs also arrive a little sooner.
- **The metric a session is scored on can't change while it runs**:
  switching the audio control metric, its formula slot, or the formula in that slot during a simple session (or while it connects) is refused with "Stop the current session before…", and Settings shows the metric in force again.
  Switching mid-session mixed both metrics into one average, time above threshold and streak, saved under the last metric's name.
  The other formula slots and the threshold stay editable, and a program session, scored on its segments' metrics, leaves the metric and the formula slots free.
- **The Session saved card fits a landscape phone**: held sideways, the card shows the stats on the left and a larger notes field on the right, with OK and Delete below both, so nothing needs scrolling; held upright it stays one column.
  The session's name moved into the title: "Session saved · 2026-10-05 07:15 - MindWave Mobile" on one line sideways, under "Session saved" upright.
  The stats lines are closer together, and upright the notes field is as tall as **Save notes** next to it.
- **Each History row says when the session ran, how it scored, and what you noted** (#49): the first line is the date, start time and name ("2026-09-26 14:30 - MindWave Mobile", or your own name after the time);
  before, a row showed only its name, so sessions from different days looked the same and a renamed session lost even its time.
  The second line names the metric the session was scored on (the one that drove the feedback sound) with its average, then the duration and the longest streak; a program session shows the program's name.
  A third line shows the first line of the session's notes, and updates as soon as notes are saved.
  Long names and notes are cut with "…" instead of overflowing.
  The session detail is titled the same way (it showed "Session #id" and a raw timestamp).
  New sessions are named "YYYY-MM-DD HH:MM - device"; the rename editor edits only the name, and a time you type into a name stays.
  Sessions recorded before the app saved their scoring metric keep their old line (average Shamatha and duration): nothing is guessed for them, and no stored session is changed.
- **The session detail and the Session saved card show what was scored** (#49):
  a **Metric** row ("Shamatha", or the program's name), an **Average** row with that metric's average (none for a program) and a **Threshold** row ("50", or "Per segment" for a program) say what the session was scored on and what Time Above Threshold and Longest Streak were measured against, and the session detail's Metrics legend marks that series with "»";
  sessions from before keep their **Avg Shamatha** and **Threshold Used** rows.
  Both cards drop Avg Meditation, the separate Avg Shamatha and Time Shamatha ≥ 90 (still stored and exported); the Session saved card adds the session's name and Longest Streak.
- **Session detail notes save themselves** (#40):
  an edit to a session's notes, tags or mood is saved when you leave the session detail — Back, another tab, or the app going to the background — with the same "Notes saved" as the **Save Notes** button, so it is no longer lost.
  Opening a session without changing anything writes nothing, and leaving saves only what you changed, so it never rates a session you haven't rated.
  Saving notes no longer reloads History, which kept its place in the list.
- **History opens at once, however long your history** (#42):
  the session list now builds only the rows on screen and reuses them as you scroll, so History opens without a full-screen spinner, and picking a day, Show All and Select / Cancel no longer rebuild every row (on a phone with a few hundred sessions each took tens of seconds, and grew with every session).
  Leaving a profile also drops its selected sessions, so Select → Export can't include another profile's sessions.
  The rename editor's Save button shows its label (it was squeezed to one letter per line), no longer reaches over the row's rename/delete buttons, and the keyboard comes up when you tap the pencil.
- **Graphs stay fast however far you zoom out** (#70):
  zoomed out, a graph now draws at most a few points per pixel column (each column's first, last, highest and lowest value), so zooming out over a long session
  — or the Raw EEG view zoomed out over its last minute
  — no longer makes every redraw slower.
  The line looks the same: no peak or dip is dropped.
- **All pop-up windows share one look, in your theme**:
  confirmations (Stop, Delete), the graph series and duration pickers, the program and formula pickers, file pickers, the profile chooser, info and diagnostic dialogs, the session-end card, the connection and loading screens and the "Notes saved" message are now the same rounded panel in the current theme's colours
  — they used to be always dark, whatever the theme.
  Every Cancel/Close button looks the same, and windows size to their content instead of leaving half the window empty.
  The quick-notes field on the session-end card now says "Quick notes" inside it (the separate label made the card too tall for a landscape phone).
- **Android app is half the size**: the APK no longer carries the build tools' Python environment by mistake.
  APK 39 MB → 20 MB; the app files unpacked on the first launch after an install or update 53 MB → 2.4 MB.

### Fixed

- **The timer length beside Start shows every timer on one line**: a timer of 100 to 119 minutes ("105m") wrapped onto two lines in its 20 dp button.
  The button now widens to its text.
- **A count of one reads "1 session"**:
  History's list heading and a profile's row in the profile picker said "1 sessions", and the export, delete, Restore and profile-delete messages and the first-run headset scan said "session(s)" or "device(s)".
  Every count the app shows now takes the singular for one.
- **History's list heading uses the whole row**: with no day picked (or in select mode) the hidden **Show All** (or **Select**) button still took its place beside the heading, so "All sessions (242 sessions)" wrapped next to an empty gap.
  Those buttons are now taken out of the row while they don't apply.
- **A selected toggle or preset is drawn bold**:
  History's **Cal** / **14d** toggle and the quick-pick presets switched to bold in their setting only, never on screen, and in the 14-day view **Cal** could wrap ("Ca / l") because its sides were measured for regular text while it was still drawn bold.
- **The Session screen keeps your formulas' names**:
  after you opened a session in History, the Session screen's custom-formula lines (their legend and the series picker) were called by that session's formula names instead of your current ones, until the app restarted.
  And a program's line kept its last formula's label after the program ended.
  Each graph now keeps its own names.
  While a program ran, the series picker also listed three program lines ("Program", "Program 2", "Program 3") whether or not the program had custom formulas; it now lists only the lines the program draws.
- **Picking another headset now uses it**:
  the connection stays open between sessions, so after picking another headset in Settings (or switching to a profile with another headset), the next Start still used the old one and recorded its session under the new one's name.
  Picking another headset now closes the old connection; while a session runs or connects, switching is refused with "Stop the current session before switching headsets."
- **Moving the threshold during a session now moves the scoring with it** (#83):
  the feedback sound followed the slider at once, but Time Above Threshold and Longest Streak kept counting against the threshold the session started with, the SHAMATHA badge kept that value too, and a session still connecting started with it.
  They now change together, once the slider stays put for half a second (a drag counts as one change, at the value where it stops).
  During a program session the slider no longer moves the sound away from the segment's target:
  the segments set the targets, so the threshold controls are locked until the program stops:
  dimmed, they don't move, and every touch on them says why.
  The graph's dashed threshold line steps where the threshold changed
  — live, after a screen lock and in History
  — instead of redrawing the whole session at the new value (with no session running, a new threshold clears the last session's graphs from the Session screen and shows its line), and the Threshold row of the Session saved card and the session detail lists the thresholds in order ("70 › 85").
  Every recorded tick now stores the metric it was scored on, its value and the threshold in force (also in CSV exports), so what a session was measured against no longer depends on settings that changed during it;
  sessions recorded before keep their single threshold.
- **A headset that drops the link while connecting no longer makes you tap Retry**:
  when the headset closed a new connection without sending data, the app reconnected by itself but then gave up a fraction of a second later, because the 8-second wait for data was still counting from the first connection;
  the new connection now gets its own 8 seconds, and its own 30 seconds to connect (a drop after the first 30 seconds, e.g. while you were still placing the sensor, ended the wait).
  Data received before such a drop also no longer counts as "headset streaming" for the new connection, which could leave the wait open with no timeout, nor starts the session on a new connection that hasn't sent anything yet.
  A headset that keeps closing the connection ends the wait at the third drop, asking you to switch it off and on.
- **Cancelling or stopping a session that is still connecting always cancels it** (#52): Cancel during "Scanning for MindWave…" no longer starts the session anyway;
  Cancel (or deleting the active profile) at the moment the headset's first data arrives no longer leaves the feedback sound playing with no session running;
  Stop right after a failed connection no longer offers to save a session that never started, and Stop as the timer ends no longer drops the headset connection;
  and a cancelled or failed program session no longer leaves the program's graph series behind.
- **A session's time in History is when it started**: the time and the name ("HH:MM - device") were taken when the session was first saved, a minute after it started.
  The session screen's start time and the graph's clock also come from the start: a session that connected while the screen was locked showed the unlock time.
- **A session the app dies in keeps its real length** (#30):
  a running session's length and stats were saved once, after its first minute, and only updated when it ended normally
  — so a session ended by a crash or by Android closing the app in the background showed about a minute in History over all of its recorded data.
  They are now saved together with the data every minute, when the app goes to the background, and when a backup is made, so History, the stats and a mid-session backup agree with the recorded data (up to the last minute, on a crash).
  A paused session keeps its length up to the pause.
- **The app crashed when zooming the session graph out over a long session**:
  once about 45 minutes or more were in view, drawing the coloured Shamatha line exceeded the phone's graphics limit for one shape and the app closed with a crash report.
  The line is now drawn in pieces that stay within the limit.
- **Switching the colour theme left parts of the app in the old colours** (#38):
  after a theme change in Settings the stats card under the session graph could turn white with white text, and the session detail, the Settings sections, the session-end card, the History 14-day bars and the graphs kept the previous theme until the app was restarted.
  Every screen now repaints at once, in both directions, including parts hidden at the moment of the switch.
  The Theme section highlights the right theme after a profile switch too, and no longer says the change needs a restart.
  Starting the app now builds the screens in your profile's theme directly; before, they were built in a default theme and then switched.
  Text on a selected button (the Metrics/Raw toggle, Cal/14d, the selected theme, selected graph series and durations) now picks the readable glyph for its colour, and two pop-up texts that were dark on the dark pop-up in the light themes (the first-run welcome, "No saved programs") are readable.
- **Time above threshold and Longest streak counted the wrong metric** (#51): in a normal (non-program) session they were measured on Meditation while the feedback sound followed Shamatha or your custom formula.
  They now count the metric that drives the sound, the live graph legend marks it with » (when that line is shown), and each session records which metric it was scored on (key, name and its average).
  Expect these two numbers to change meaning from this version on; earlier sessions keep their old values, which were measured on Meditation.
- **Taps on a session's Notes field often went to the graph instead** (#66):
  once the session detail was scrolled down to Notes (always in landscape, and on phones where the detail is taller than the screen), the graph scrolled out of view below still claimed taps in the area it would occupy unscrolled, so the Notes field rarely took focus.
  Graphs now only receive taps where they are actually drawn, in their own coordinates, so every visible part of a graph takes taps, drags and pinches.
  A vertical swipe over a graph now scrolls the page (horizontal drags still pan the graph), which matters in landscape, where the session graph fills the screen above the stats and Start/Stop.
  Pinch-zoom on a graph inside a scrolled page works reliably.
- **Deleting a session from History rebuilt the whole list** (#56):
  with a few hundred sessions the phone showed a full-screen "Loading history…" spinner for about 20 seconds after one delete and then jumped back to the top of the list, and in one report the list came back blank until the app was restarted.
  A delete now removes just that row, keeps your place and any day filter, and updates the count and the calendar/14-day bars at once; renaming a session no longer rebuilds the list either.
  The blank list itself came from the scroll position running away when the list was rebuilt right after a fling past its end; the list now always lands at the top, visible.
  Reloading History also keeps an active day filter, and switching or deleting a profile no longer leaves the previous profile's sessions in History (or in Select / Export).
- **Restore on Android reported "Permission denied" and skipped the relaunch** (#63):
  the backup's data was in fact copied over the database, but copying the file's metadata then failed, so the app showed a `restore_failed` report and kept running on the pre-restore state instead of asking for a relaunch.
  Restore now copies only the data, into a temp file that replaces the database in one step (a failed copy leaves the current database untouched), removes the old database's leftover journal files, and deletes its temporary copy of the picked backup on every outcome.
  After a restore that does fail, settings changes are saved again (they were silently dropped for the rest of that run), and a desktop backup can no longer be saved over the app's own live database file.
- **A quick double tap on a confirm dialog could run its action twice**, and OK tapped right after Cancel could still run it: the dialog kept accepting taps while it faded out.
  Every confirm (Stop, Restore, delete, program save/load) now acts once.
- **A single tap could delete a session, and session notes were easily lost** (#39):
  the Stop dialog's **Discard** deleted the session at once with no confirmation, and closing the end card with **Close** or **View in History** threw away notes you had typed.
  Stop now asks "Stop session?" and always saves — like a timer or lost-signal ending — and every ending shows the same **Session saved** card:
  **Save notes** saves them on the spot, **OK** keeps notes you typed but didn't save (also when the app goes to the background or is closed), and **Delete session** asks for confirmation first.
  A user Stop during a Session Program now also restores the graph's series and clears the training marker, as the other endings already did.
  Saving notes no longer clears the session's tags and mood, and a failed save is reported instead of silently ignored.
- **After Stop → Cancel during a pause, the session counted double**:
  pressing Stop and then Cancel while paused, and then Resume, made the session process every update twice until the next pause or stop
  — the timer ran at double speed (ending a timed session early), the graph ran ahead of the clock, and time above threshold, longest streak and time at 90+ were inflated.
  Each session now runs exactly one update loop.
- **Pause → Resume silenced the feedback sound for the rest of the session** (#37):
  after resuming, neither the below-threshold sound nor the reward sound came back until the session was stopped, while the sinking bell and distraction chime kept playing, so it sounded as if the feedback sound had changed.
  Pause now keeps the session's sounds and Resume brings the same ones back.
- **The live session graph made the app stutter more the longer a session ran**:
  each update redrew the coloured Shamatha line as hundreds of separate pieces and re-rendered every axis label, so by a few minutes in a single redraw took up to ~200 ms on the phone and the screen hitched twice a second.
  It is now drawn as one shape with labels reused: the worst redraw is ~40 ms and frame hitches ~70 ms.
  The Shamatha line's colour now follows the value along every pixel, so a steep jump shows a smooth blue→red gradient.
- **After a glance at Raw EEG, the hidden raw graphs kept drawing**: switching back to Metrics left the raw and band graphs redrawing off-screen every update (~130 ms each on the phone, more than the visible graph).
  Hidden graphs now pause and catch up when shown again.
- **Time labels overlapped at wide zoom**: zoomed out to tens of minutes, the session graph drew a time label every 10 seconds on top of each other; marks are now spaced to stay readable at any zoom (10 s, 15 s, 30 s, 1 min … 2 h).
- **No alert sound when a session ended on lost signal**:
  when a session auto-stopped because the headset stopped sending data or the Bluetooth link dropped, the warble that should tell you so was cut off within milliseconds by the audio shutdown that follows it, so the session ended silently.
  The warble now plays to the end.
- **Settings leaked between profiles / weren't reset for a new profile.**
  Most settings (threshold, audio metric, feedback/reward sounds, alert toggles, timer, line width, rotation, zoom, marker hotkey, stats view, device mode) were only *applied if present* on load, so switching to a profile that hadn't set one
  — or creating a fresh profile after another was active
  — kept the previous profile's value instead of the default.
  All per-user settings now load through a single registry that always applies a defined default, so each profile is fully isolated.
  (Also fixes saved programs and other per-user UI showing the previous/deleted profile's data.)
- **Deleting a profile left its data behind.**
  `delete_user` only removed the profile row, orphaning its sessions (which could still appear in the All-Users history view), metrics, and settings.
  It now purges all of the deleted profile's data.

- **Mid-session backup captured stale settings** (issue #30):
  several settings (threshold, audio-drive metric, feedback/reward source, alert toggles, …) were only written to the database on pause/stop, so a **Backup** taken mid-session saved their *last-saved* values and a later restore silently reverted them.
  Backup now flushes current settings first, and settings persist **as you change them** (so they also survive an Android force-kill) — sliders and typed paths once they settle, taps immediately — with the batch save kept as a backstop.
  The **Restore** confirmation now states it replaces the **entire database** (with the number of profiles and sessions), and Backup and Restore both note that custom sound **files** are not stored in a backup.
  A missing custom **timer gong** file is now reported at session start and by its **Test** button (together with any missing feedback/reward file, in one message), instead of silently falling back to the default gong.
- **App could run with no active user, silently dropping per-user actions** (issue #29):
  after a reinstall, a restored/edited database, deleting the active profile, or a corrupt `last_user_id`, the app started usable but with no user selected
  — so saving a Session Program (and other per-user actions) silently did nothing, and History/Diary could show every profile's sessions commingled.
  The app now hard-gates on a resolved user (a blocking, un-escapable profile picker;
  the bottom nav stays disabled until you choose or create one), re-gates when you delete the active profile, and never falls through to all-profiles data for an unset user.
  Per-user actions now explain "select a profile" instead of failing silently; and a database connection closed while the app is still running (e.g. after a restore) self-heals instead of dropping writes.
- **"Off" audio feedback still played rain below threshold**:
  with the below-threshold sound set to Off (dual-zone feedback, v1.4.0), a session prepared no players, but the start path treated the empty set as "not yet configured" and fell back to a rain loop
  — so noise played anyway (most visible in program mode).
  The start path now plays only the configured channels (empty = silent); the Settings "Test" button still previews the rain sweep explicitly.
- **Headset could stop streaming until power-cycled after a cancelled or timed-out connect** (Android):
  the MindWave accepts only one Bluetooth connection, and a connect that was cancelled or hit the 30 s timeout could still complete in the background and hold that connection open with nobody reading it
  — so the next **Start** connected but got no data until the headset was switched off and on.
  The app now closes any connection it no longer owns, closes every failed connection attempt, and won't start a second reader while the previous one is winding down.
  Bluetooth data is now read in bulk (was one byte per call, ~4000 calls/s) on a raised-priority thread so the reader keeps up with the headset's 512 Hz stream, and the last-resort channel-1 connection fallback, which never actually ran, now works.
- **Cancel during "Connecting…" froze the app and then showed a false "Connection failed" error**:
  with the headset off or out of range, tapping **Cancel** blocked the screen for several seconds while the app waited for the connection attempt to give up (on desktop Linux and with a serial splitter too), then reported a connection failure you hadn't had ("Check device is on and paired").
  Cancel now aborts the attempt immediately and returns quietly to idle;
  a **Start** tapped while a previous attempt is still closing says so ("Previous connection is still closing — retry in a few seconds") instead of starting a second, competing connection.
  **Stop** during "Connecting…" now also closes the connection overlay instead of leaving a frozen countdown on screen.
- **Phone stayed awake after a failed connection** (Android): when connecting failed (e.g. headset off), the app kept its wake lock and the foreground "session" notification running until the next session.
  They are now released on every way a connection attempt ends.
- **Cancelling before any session had started could crash the app** (e.g. Cancel on "Scanning for MindWave…" right after launch).
- **Switching profiles during a session changed that session's settings underneath it**:
  picking another profile (or the All-Users view) while a session was running or connecting loaded that profile's timer, threshold and sounds into the running session
  — a program's auto-stop could be switched off, or an untimed session could suddenly end on the other profile's timer and be saved under it.
  Switching profiles is now refused until the session is stopped ("Session in progress").
- **Dialog text could be cut off**: in landscape (or with a larger font) the Restore confirmation silently dropped the lines that didn't fit — including "This cannot be undone" — before an irreversible replace;
  information messages (e.g. "Session in progress"), the profile and session delete confirmations and the export result had the same flaw.
  All of them now size to their text and scroll when it's longer than the screen.
- **A storage error while changing a setting or tapping Backup closed the app**:
  a database write that failed (e.g. database locked by another program on desktop, disk full) escaped into the crash dialog, which exits the app, and aborted a backup that would have worked.
  It's now reported as a normal error message and the backup continues.
- **Dragging the threshold slider or typing a gong path wrote to storage on every step** (up to ~160 writes for one drag, one per keystroke), on the UI thread; each change is now saved once, half a second after you stop.
- **After a timed or program session, Restore was refused with "Session in progress"** (with Stop disabled) until another session was started and stopped, and deleting the active profile in that state also deleted the session just saved.
- **Rare crash or lost session data from overlapping database writes**: a setting change or Backup landing during the session's 60-second save could crash the app, drop up to a minute of recorded metrics, or save duplicate rows.
  Database writes from the session and the UI are now serialized.
- **Backup gave no visible confirmation**: the "Backup saved" note appeared only as a small line at the bottom of the Data Backup section, easy to miss.
  A **Backup saved** dialog now confirms it (with the reminder that custom sound files are not included).
- **Android backup dialog came up with an empty file name**, so each backup had to be named by hand.
  It now suggests `eeg_backup_<profile>_<date>_<time>.db`.
- **"Press back again to exit" hint never appeared on Android**: the first back press on the Session screen now shows it, as intended.
- **Deleting a profile didn't say its sessions go with it**: the confirmation said only "All their settings will be lost"; it now states how many sessions will be permanently deleted with the profile.

## [1.4.0] - 2026-06-29

### Added

- **Multi-select CSV export from History** (issue #7):
  a **Select** button on the History list enters selection mode
  — tap rows to check them, **Select all** / **Cancel**, then **Export N** bundles the chosen sessions into one **ZIP of per-session CSVs** (each `session_<id>.csv`, the existing format).
  Export runs off the UI thread behind the spinner and lands in `Documents/EEGMeditation/` (Android) / a Documents folder (desktop).
- **Dual-zone audio feedback** (issues #12, #9): the feedback now has two independently-chosen channels.
  The **below-threshold** sound (the existing noise, default Rain) fades out as you approach your threshold;
  a new **above-threshold reward** sound (default Off; Tone/Rain/Custom) fades *in* and rises the further you exceed the threshold (to full at +30), giving a positive cue once you reach shamatha.
  Either channel can be set to **Off** (no sound).
  The two cross-fade cleanly at the threshold.
  Settings → Audio.
  Subsumes the "sound after reaching shamatha" request (#9).
- **App version on the Android splash + About**: the startup presplash now shows the version (e.g. `v1.3.0`) under the logo, and Settings → Help → About is bumped to match — so you can tell at a glance which build is installed.
  The splash is regenerated by `tools/gen_presplash.py` (reads `APP_VERSION`, stamps a pristine `presplash_base.png`); rerun it after a version bump.
- **Per-band power breakdown in the diary** (issue #8): each session's detail now shows total power per frequency band as a **sortable table** — colored share bars with Power and % columns.
  A **Detailed / Grouped** toggle switches between the 8 sub-bands (delta / theta / alpha1 / alpha2 / beta1 / beta2 / gamma1 / gamma2) and the 5 collapsed bands (alpha = alpha1+alpha2, etc.).
  Tap a column header to sort (tap again to reverse); the view mode and sort persist per user.
  Computed on read by summing the already-recorded per-tick band powers — no schema change.
- **Shamatha reached is now obvious on the session screen** (issue #13):
  when your shamatha score holds at or above your meditation threshold, the status text turns into a bold `SHAMATHA` label on a green pill, then reverts when you drop back below.
  A short debounce (1.5 s above to enter, 1.5 s below to exit) keeps it from flickering on the 2 Hz signal.

### Changed

- **Distraction and Sinking now match the original Vernihor app.**
  These two metrics were a clean-room sigmoid redesign in the rewrite; they are now ported term-for-term from the original.
  Distraction is the raw `(beta1+beta2)/alpha1` ratio modulated by `(140 − shamatha)` and zeroed when alpha dominates; Sinking is alpha2-deficit driven, gamma-damped, and similarly gated.
  The shamatha/meditation score is unchanged (it was already a faithful port).
  Live and newly-recorded sessions use the new formulas; **existing sessions are unaffected** — the diary reads each session's stored values rather than recomputing them.
  Every session now records an `engine_version` so stored metric values stay attributable to the formula set that produced them.
- **Android releases are now signed with a fixed release key** (CI).
  GitHub release APKs were debug-signed with an ephemeral per-build key, so users could not install a new APK over an old one (signature mismatch) and were forced to uninstall — wiping their local database.
  The release workflow now signs with a consistent keystore (from GitHub secrets), so **future updates install in place and keep all sessions/settings**.
  Setup: `docs/ANDROID_SIGNING.md`.
  (Note: the first signed build is still a signature change vs. already-installed debug builds, so that one update still requires a reinstall.)

## [1.3.0] - 2026-06-27

### Fixed

- **Android database backup crashed, then couldn't reach /sdcard**:
  `make_backup` opened SQLite directly on `/sdcard` (FUSE storage can't provide the locks SQLite needs → `SQLITE_CANTOPEN`), and even after staging the backup in internal storage, scoped storage (targetSdk 33) blocked the copy with `EACCES` regardless of `WRITE_EXTERNAL_STORAGE` (and `MANAGE_EXTERNAL_STORAGE` doesn't exist on Android 10 / API 29).
  Android backup/restore now use the Storage Access Framework: a system "Save as" / "Open" dialog lets you choose the location, and bytes stream through the returned `content://` URI.
  No storage permission needed, the backup survives uninstall, and it mirrors the desktop file picker.
- **Disabled session buttons were invisible on light themes**:
  Kivy's `Label` draws `disabled_color` (default white at 30 % alpha → invisible on light cards), not `color`, while disabled — so the dimmed grey computed for the disabled Start/Pause/Stop/Mark glyphs was never used.
  `StyledButton` now sets `disabled_color` too, so disabled glyphs stay a legible dimmed grey on every theme.
- **Android release build failed in CI**: python-for-android `master` now builds each recipe in an isolated venv that pulls Cython 3.1.x, whose generated C fails to compile Kivy 2.3.0.
  Pinned `p4a.branch` to the known-good `v2024.01.21`.
- **Timer-end gong was silent on desktop**: `AudioEngine.stop()` unloaded the gong's `SoundLoader` sound one frame after it started — the timer-expiry path defers `stop()` to the main thread, after the gong is already playing.
  `stop()` no longer touches the gong; it now rings at program and timer end on desktop (Android was already handled via a separate `MediaPlayer`).
- **Program editor controls were unresponsive**: the hidden mode container's `disabled` children extended beyond their zero height and swallowed taps across the entire Timer / Program section.
  The active controls are now swapped into and out of the widget tree instead of merely hidden, so collapsed controls have no geometry on the touch layer.
- **Segment rows displayed in reverse order**: new segments were prepended to the editor list.
  They now append at the bottom, matching program execution order.
- **A program session leaked its timer into the next simple session**: starting a new simple session after a program session kept the program's total duration in the timer, which then auto-stopped the session early.
  Session start now re-syncs the timer from Settings for simple sessions.
- **The diary recorded later edits instead of the program that actually ran**: the `session_program` JSON was saved from the live settings state at stop time rather than from a snapshot taken at start.
  The snapshot is now captured at session start and is what gets persisted and replayed in the diary.
- **Series-picker Close button blended into the selected metrics on the green themes**: it was a `PRIMARY` (green) fill, nearly identical to the green `ACCENT` "selected" pills on Dark/Light Green.
  It's now a neutral outlined button (grey border, `TC.TEXT` label), distinct from the pills on every palette.
- **Opening a session froze the UI for ~4s on long sessions**:
  the diary's raw-EEG `_synthesize_waveform` generated the *whole* session at 512 Hz (≈1.4M samples for a 47-min session → ~11.5M `math.sin` calls) but the graph's deque only keeps the last 60 s — so 99.5 % was computed then discarded.
  It now synthesizes only the retained tail (preserving the global sample phase so the tail is bit-identical), cutting the synth from **3604 ms → 75 ms** and total session-open from **3993 ms → 569 ms** on-device.
  The diary load also now runs off the UI thread behind a loading spinner.
- **Legend labels overlapped / were clipped with many series**: every legend was a single-row `BoxLayout` that split the width equally, so 6 metrics + 3 custom formulas overlapped (on-graph) or ran off the edge (fullscreen).
  A new wrapping `LegendBar` (flow layout) flows labels and wraps to extra rows, sizing each label to its text — all series stay readable on the live, diary and fullscreen legends.
- **History tab froze for ~0.9s building the session list**: 76 rows were built in one synchronous loop on the UI thread.
  Rows now build in chunks across frames (`Clock`), behind a loading spinner, so the UI stays responsive and the first rows appear quickly.
- **Graph expand / series-picker glyphs were illegible off the dark-blue theme**:
  `_draw_icon_backing` used a fixed 40 %-black backing with a near-white glyph — on light palettes it rendered as a grey box with an invisible glyph, and on the dark palettes it sat *darker* than the graph background.
  The backing is now fully transparent; the glyphs draw directly on the graph in `TC.TEXT`, which contrasts on every palette (light on dark themes, dark on light).
- **Single hardware-back press left the app instantly**: the Android back button wasn't handled, so Kivy's default fired and one press dropped you to the launcher.
  Back is now consumed (`Window.on_keyboard`, key 27) and routed — see Added.
- **Settings section headers stole/ate taps after scrolling (a collapsed User Profile picker switched the user when you tapped Threshold)**:
  a collapsed `ThemedAccordion` section left its content laid out inside a zero-height `ScrollView` — display-clipped but still occupying the *touch* layer.
  Through the nested-ScrollView simulated-click transform, a hidden user-row button's `collide_point` matched a tap aimed at a section header below it, grabbed the touch, and fired its `on_release` (switching the active user).
  Collapsing a section now detaches its content from the ScrollView (re-attached on expand), so it has no geometry to overlap and taps reach the real visible header.
  Found by instrumenting the touch path on-device.
- **Metrics/Raw EEG view toggle unresponsive when the session layout overflowed into scroll mode** (e.g. desktop/landscape):
  `GraphAwareScrollView` matched graphs by their *logical* bounds, which extend past the visible viewport, so it stole touches aimed at widgets sitting outside the ScrollView (the toggle above the graph).
  It now only intercepts touches within its own viewport (a `collide_point` guard on `on_touch_down`/`on_scroll_start`).
  Found via an automated button-by-button click pass.
- **Session ended instantly when starting with a real device + timer**: on the BT-connect path `start_countdown()` was dispatched to the main thread while the tick thread proceeded to `tick()`;
  if the main thread stalled at connect, `remaining` was still 0 and the timer fired on the first tick (a 0-second "timer-ended" session).
  The countdown is now armed on the tick thread before the loop can read it.
- **History duration showed 0**: `compute_statistics()` read the `_elapsed` field (0 until `stop()`), so the 60-second partial flush wrote a duration-0 row that persisted if the app was later killed.
  It now uses the live `elapsed_seconds`.
- **Session lost / app frozen at timer end with the screen locked**:
  `_audio.stop()` ran on the daemon tick thread and called `MediaPlayer.release()`, which synchronizes with the player's event handler on the **main Looper**
  — paused during lock
  — and deadlocked the tick thread, so the session never saved and the noise never stopped.
  Timer-end now persists the session first on the tick thread, silences the noise with a non-blocking `mute()`, and defers the real teardown to the main thread.
- **Meditation gong did not ring at timer end while locked**: the bell used SoundLoader, which Android silences during screen lock.
  The timer gong now plays through a one-shot `MediaPlayer` (USAGE_MEDIA) so it sounds at the timer end with the screen off.
- **Stale graph after a locked timer session**: closing the summary revealed a graph covering only the pre-lock seconds (the locked portion never reached the live graph via the per-tick path).
  The live graphs are now reloaded in one batch from the session-lifetime mirror buffers on both resume and finish, and the header timer is synced to the final duration.
- **Delete-confirmation dialog text invisible in light themes**: the session/user name used `C.TEXT` (dark) on Kivy's always-dark popup chrome.
  Added a theme-independent `POPUP_TEXT` constant and a `text_size` binding (wrap) for the History session-delete and Settings user-delete dialogs.
- **White-noise could play while the connect overlay was still visible**: audio start is now dispatched atomically with hiding the overlay instead of starting on the tick thread ahead of it.
  `MediaPlayer.unload()` always calls `release()` even if `stop()` raised, and audio-teardown failures are logged instead of silently swallowed.

### Added

- **Selectable feedback sound** (issue #10): choose Rain (original), a built-in Tone drone, or a custom audio file (wav/mp3/ogg/flac/m4a) in Settings → Audio as the continuous feedback channel.
  The volume modulation is unchanged — it still tracks the active metric.
  Each program segment also has a **Feedback** picker (Default / Rain / Tone / Custom);
  "Default" inherits the global selection, and the source switches at each segment boundary lock-safely via `set_active_feedback` (setVolume-only, no mid-session teardown).
- **Session Program** (issue #6): programmable per-segment sessions as an alternative to a single fixed-duration timer.
  - Settings → Timer now has a **Simple | Program** toggle.
    Simple = existing single-duration timer (unchanged).
    Program reveals a segment editor.
  - Each segment row specifies: duration (minutes), a **formula** (Shamatha, Meditation, NS Attention, NS Meditation, or any saved custom formula), a **target** level, and an **end-cue** sound (Chime or Warble).
  - **+ Add Segment**, per-row delete, total-duration readout.
    Named programs can be saved and reloaded; the saved-programs library is per-user.
  - The program's total duration becomes the session timer; the session auto-stops at the last segment's end via the existing timer-end path (gong plays).
  - At each segment boundary a transition chime plays; the active target, audio-driver formula, and "time above target" stat all follow the current segment.
  - A **stepped threshold line** is drawn on both the live session metrics graph and the diary metrics graph (each segment's target over its time range).
  - The program that ran is recorded per session (`sessions.session_program` column); the diary replays the stepped threshold line from that record.
  - Per-segment feedback sound picker shipped in issue #10 (see Selectable feedback sound entry above).
- **Saved-program overwrite confirmation**: saving a program whose name already exists prompts an "Overwrite?" confirmation and replaces the existing entry instead of creating a duplicate.
  Loading and deleting saved programs also show a confirmation prompt.
  After loading a program, its name is pre-filled in the name field so a subsequent save overwrites it in place.
- **"Loaded:" program label in the segment editor**: the editor header shows `Loaded: <name>` (or `Loaded: (unsaved)`) and pre-fills the name field, so it is always clear which saved program is currently loaded.
- **Program indicator on the Session duration button**: when Program mode is active the duration button on the Session screen shows a large **P** instead of a duration.
  Switching timer mode in Settings and returning to the Session tab updates the button immediately.
  The duration popup gained a **Programs…** quick-picker that loads a saved program directly from the session screen, shows the loaded program's name on the button, and highlights the currently loaded program in the list.
- **Per-segment series highlighting on the live metrics graph**: the graph auto-shows the formula series being trained in the current segment and marks it with a bold `» ` prefix in the legend.
  A segment's custom formula is plotted on a dedicated line named after the formula; the user's manually-shown custom slots are hidden while the program drives its own and restored at session end.
- **Settings "Timer" section renamed to "Timer / Program"**: the Enable-Timer checkbox is now shown only in Simple mode (a program always drives the timer, so the toggle is irrelevant in Program mode).
- **Text inputs center-aligned**: all single-line text input fields (name, duration, formula expression, etc.) now align their text horizontally and vertically to center; multiline fields (notes) retain left/top alignment.
- **Threshold ± steppers**: Settings → Threshold now has `−` / `+` buttons that nudge the value by 5 (clamped 20–180), alongside the slider and quick presets, for fine control.
- **More timer presets**: Settings → Timer and the live-session duration picker gained 30 min, 1 h, 1 h 30 min and 2 h presets (slider already went to 120).
  The session-screen duration picker now lays its timed presets out in a 2-column grid with "Free" full-width below, so it stays compact.
- **`[PERF]` timing harness** (`app/logger.py` `timed(label)` context manager): logs block wall-time when `EEG_PERF=1` (off by default).
  Used to instrument the History and diary load/render paths; grep logs for `[PERF]`.
- **Loading spinner on slow loads**: the previously-unwired `LoadingOverlay` now backs the diary session-open (off-thread DB/compute, render dispatched to main) and the chunked History list build.
- **Android back-button navigation** (issue #4, F3):
  the hardware back button is now handled with a precedence chain
  — close an open fullscreen graph → dismiss an open popup (let the `ModalView` self-dismiss) → Diary detail back to History → any non-root tab (History/Settings) back to Session → on the Session root, **double-tap within 2 s to exit** (first press shows a "Press back again to exit" Android toast).
  Bound via `Window.on_keyboard`, consuming key 27 so Kivy's default exit-on-escape never fires.
- **Close-circle fullscreen button**:
  the fullscreen graph's red "Close" text button is now a transparent close-circle glyph (`Icons.CLOSE_CIRCLE_OUTLINE`, `C.TEXT`), matching the stroked, theme-aware look of the on-graph expand/series glyphs.
- **Three named custom formula slots** (issue #4, F4): Settings → Custom Formula now has three independent named slots (Slot 1 / 2 / 3), each with a name field, expression input, Apply, Save, and a per-slot status line.
  Slot names are shown as the series label on the live metrics graph (`set_series_name`).
  One slot at a time drives the audio noise channel — the `[1][2][3]` selector below the "Custom Formula" audio-metric radio binds `audio_formula_index`; if the selected slot has no valid formula, the engine falls back to shamatha.
  The on-graph series picker on the live metrics graph shows a **Choose…** button on each custom-formula row to assign a saved library formula to that slot without opening Settings.
  All three slots share one Y-axis (scale 200, reference line at 100).
  Active slot names and expressions persist as `active_formulas` (JSON, per-user); the audio index persists as `audio_formula_index` (flat KV, per-user).
  Legacy single-formula users are migrated: slot 1 seeds from the old `custom_formula` scalar.
- **Per-session formula replay in the diary** (issue #4, F4): each session now records the custom formulas active during it (name, expression, visibility, audio-drive flag) in the `sessions.custom_formulas` JSON column at save time.
  Opening the session in the diary rebuilds those evaluators and **recomputes** their series from the session's own stored band powers — so History shows the formulas (and names) that were active *then*, not today's edits.
  Recompute reuses the existing `recompute_formula_series` infra; injection happens before the diary graph populates and is reset per session.
  Malformed/missing records are tolerated (no crash, empty series).
- **On-graph series picker** (issue #4, F2): a list-glyph in each graph's top-left (mirroring the top-right expand glyph) opens a multi-select popup to choose which series are plotted; toggles update the graph + legend live.
  The picker is now wired on **every** multi-series graph — live metrics/band and diary metrics/raw-freq — by a single presenter (`_present_series_picker`) that reads each graph's own catalog, labels and colors;
  single-series graphs (raw waveform) are skipped since a picker there could only blank the line.
  Both affordances are drawn into the graph canvas and hit-tested in window coordinates, so neither can be starved by the ScrollView.
  Selection persists per-user per-graph as `graph_series_<graph_id>` (JSON); the live metrics graph migrates the legacy per-metric `toggle_<key>` rows, other graphs default to all-visible.
  The former **Settings → Graph Metrics** checkbox section (and "Show Custom Formula") was removed — the on-graph picker is now the single series-selection UI (subsume).
- **Fullscreen-expandable graphs** (issue #4, F1): every time-series graph shows a top-right expand glyph; tapping it opens the graph in a full-window overlay with a Close button.
  Implemented once in the shared `ScrollableGraphWidget` (`set_expand_callback`), wired to all live + diary graphs via one presenter.
  The graph is *reparented* (not cloned) into a root `FloatLayout` overlay, so a live session graph keeps updating in fullscreen; Close restores it to its original parent/size.
  A full-window overlay (not a `Popup`) is used so the graph reaches every edge.
- **Graph UX infrastructure** (foundation for the rest of issue #4):
  - `app/ui/touch_utils.py` — `point_in_rect(px, py, rect)`, the shared transform-safe sub-region hit-test primitive (touches arrive in widget-local space; the recurring bug was a responsive area not matching the visible one).
    Used by the expand glyph; the History/user-picker manual routers are candidates to migrate.
  - `LoadingOverlay` widget (`app/ui/widgets/loading_overlay.py`) — reusable dimmed modal spinner (status + animated dots, theme-aware, collapses out of the touch chain when hidden).
    Mounted app-global by wrapping the root in a `FloatLayout`; driven via `EEGMeditationApp.show_loading(text)` / `hide_loading()`.
  - `DatabaseManager.get_user_json_setting()` / `set_user_json_setting()` — JSON-encoded per-user settings over the existing flat KV store (basis for per-graph series selection and active-formula lists).
- **History view toggle**: Calendar heatmap / 14-day bar chart segmented control on the History screen.
  Both views share day-tap-to-filter behavior.
  Selection persists per user as `history_view_mode`.
- **`Last14DaysBars` widget** (`app/ui/history_screen.py`) — bar chart of the last 14 days' avg shamatha, mirroring `CalendarHeatmap`'s public API.
- **Shared `UserPickerForm`** widget (`app/ui/widgets/user_picker.py`) used by the wizard, the first-run popup, and Settings → User Profile.
  Existing profiles are listed; typing a duplicate name surfaces an inline "Use existing 'X'" / "Change name" choice instead of failing silently.
- **Wizard skip-step-2** when an existing profile with a saved BT device is picked — onboarding goes directly to the live session.
- **Settings → Data Backup** section with **Backup database** / **Restore database** buttons.
  - Backup uses SQLite's online `Connection.backup()` API (transaction-safe).
  - Android writes to `/sdcard/Documents/EEGMeditation/meditation_backup_YYYYMMDD_HHMMSS.db` (visible to file managers, Telegram, `adb pull`).
  - Desktop opens a Kivy `FileChooserPopup`.
  - Restore validates that the file is a real SQLite DB with `users` and `sessions` tables, asks for confirmation, then force-restarts the app via a "Please relaunch" popup.
- **`DatabaseManager.find_user_by_name`** and typed **`UserExistsError`** raised by `create_user` on duplicate.
- **`crash_handler.queue_pre_app_error` / `flush_pre_app_errors`** for diagnostics that occur before the Kivy app is up (e.g. `config.py` migrations).
  Replayed from `EEGMeditationApp.on_start()`.

### Changed

- **Desktop DB path moved** from project-root / next-to-binary to the platform user-data folder:
  - Linux: `${XDG_DATA_HOME:-~/.local/share}/EEGMeditation/`
  - Windows: `%APPDATA%\EEGMeditation\`
  - macOS: `~/Library/Application Support/EEGMeditation/`

  On first launch, an existing DB at the old path is copied across automatically.
  The old file is left in place for manual rollback — you can safely delete it after verifying the move worked.
- **DB migration failures** (Android `/sdcard → app_storage_path`, desktop legacy → user-data) now surface a diagnostic via the in-app error dialog instead of being silently swallowed.
  **Project policy**: any I/O exception we can't reasonably ignore must use `report_soft_error(label, detail)` (or `queue_pre_app_error` if pre-app-start).

### Removed

- **`AnalyticsScreen`, `HomeScreen`, `AnalyticsAggregator`** — unreachable from the bottom nav.
  Their functionality is replaced by the new History view toggle.
  Roadmap entry added for a project-wide dead-code audit.

## [1.2.0] - 2026-04-27

### Fixed (timer overhaul, folded into the v1.2.0 retag)

- **Timer-end sound was inaudible**: when the meditation timer expired, the bell was started by the tick thread and then unloaded ~10–50 ms later by the immediate `_audio.stop()` inside `_stop_and_save`.
  The log line "Timer sound: default bell" appeared but no audible bell played.
  Reordered the timer-expiry path to play the bell *after* `_stop_and_save` (so the engine teardown can't truncate it) and added `AudioEngine.stop_timer_bell()`.
  The bell now keeps playing on the summary card until the file ends naturally, or the user taps any summary button (Save / View in History / Close), which calls `stop_timer_bell` first.
  Starting a new session also pre-emptively stops any leftover bell.
- **Custom timer-end sound was unreachable in the UI**:
  the path input, Browse (file chooser) and Test buttons lived on `app/ui/timer_screen.py`, which was registered in the screen manager but had no nav entry, so no user could actually set a custom WAV.
  Moved those controls into Settings → Timer accordion.
  The orphan `TimerScreen` is removed; the countdown logic moved to the headless `app/session/timer_state.py` (`TimerState`).
- **Custom timer-end sound was not restored at launch**: the path was written to user settings but read back into the orphan widget, effectively losing it on every launch.
  The persisted value now restores into both `TimerState` and the new Settings input.

### Added (timer overhaul, folded into the v1.2.0 retag)

- `AudioEngine.stop_timer_bell()` — stop only the timer-end bell early, used by summary-button handlers to honour user-driven dismissals.
- `TimerState` — Kivy-free model with `enabled`, `duration_minutes`, `remaining_seconds`, `custom_sound_path`, `start_countdown()`, `tick()` and `reset()`.
  Drives the session tick loop directly.
- **Default timer-end bell is now deeper and longer** (220 Hz fundamental, 4 s decay vs the previous 800 Hz / 0.6 s tingsha).
  Generated to a separate `timer_bell.wav` so the sinking-alert bell stays short and high for crisp mid-session pings.
  Configurable via `APP.TIMER_BELL_FREQUENCY` / `APP.TIMER_BELL_DURATION`.
- **Test button doubles as a Stop button.**
  Tapping Test in Settings → Timer starts the configured sound and flips the button text to "Stop"; tapping it again interrupts playback.
  The button reverts to "Test" automatically when the file ends naturally (Sound.on_stop binding, scheduled on the main thread).

### Removed (timer overhaul, folded into the v1.2.0 retag)

- `app/ui/timer_screen.py` — the orphan `TimerScreen` UI was unreachable through the bottom nav (which only lists session / history / settings) and its widgets (countdown label, file picker, Test Sound) were dead code.
  Functionality moved as described above.

### Added

- Landscape-aware Live Session layout with pinned bottom bar and scrollable body.
- Global crash handler with markdown report copied to clipboard.
- Multi-hour locked-screen operation on Android via foreground service + partial wake lock.
- Short warble alert when a session terminates unexpectedly (BT lost, stale data).
- Toggle between live and aggregate stats on the bottom of the session screen.
- **Session duration picker on the Live Session screen.**
  The Start controls now split into a simple `Start` button and an adjacent duration-picker button that shows the active choice (e.g. `▼ 10 min` or `▼ Free`).
  Tapping the duration button opens a modal popup with five preset choices (**5 / 10 / 15 / 20 min** or **Free**); the current preset is highlighted.
  Picking one applies the timer and dismisses the popup.
  Start simply begins the session with whatever is set.
  Settings → Timer preset row aligned to [5, 10, 15, 20] for consistency.
- `StyledButton(vertical=True)` for 2-row icon-top/text-bottom buttons.
- `GraphAwareScrollView` yields drag and multi-touch to graph widgets (press-drag scrolls time axis; pinch zooms).
- Custom `_DurationPickerButton` (compact 2-row pill) for the Live Session timer dropdown.
- Live/Aggregate stats toggle on the Live Session screen, persisted per user.
- Default Shamatha-only metric legend for new users.
- Adaptive landscape layout (`_compute_graph_height_adaptive`).

### Changed

- 2 Hz session tick moved from Kivy Clock to a daemon thread; UI updates dispatched via `Clock.schedule_once`.
- Android noise channel uses `MediaPlayer` (with `USAGE_MEDIA` audio attributes) so audio survives screen lock.
- `on_pause()` always returns True (the previous False return was killing the app on screen lock).
- History row touch routing replaced with a single `_list_touch_down` handler at the session-list level (Android tap-target reliability).
- Bottom-bar action buttons (Start/Pause/Stop/Mark) render as 2-row icon+text.

### Fixed

- Connect-overlay countdown freezing on slow BT connects (`_stop_tick_thread` no longer joins the current thread).
- Sinking bell / distraction chime default OFF for new users.
- Stats toggle button vertical alignment + clearer "LIVE"/"AVG" text.
- **Settings → Device list clipped to a single row on Android.**
  When the Device accordion section was opened *before* the Bluetooth scan populated the list, `_AccordionSection._scroll.height` snapshotted the empty content height and never grew when rows were appended later.
  The `_content.minimum_height` is now bound to `_update_height`, so the ScrollView tracks grandchild growth.

### Added

- **Multi-device picker.**
  When more than one paired device matches `mindwave`/`neurosky` (case-insensitive) on auto-scan or on session start, the app no longer silently picks the first one
  — it routes the user to Settings → Device, opens the section, scrolls it into view, shows a "pick one" banner and lists only the matching devices.
  The banner is cleared automatically once a device connects.
  (`SettingsScreen.focus_device_section`, `EEGMeditationApp._filter_mindwave`.)
- **Soft-error / diagnostics dialog.**
  New `crash_handler.report_soft_error(label, detail)` reuses the crash dialog with a non-fatal banner and a "Close" button (no `app.stop()`).
  Per-label cooldown (60 s) prevents one flaky subsystem from spamming the user.
  Wired to the BT-connect-failure path so users get a copy-pasteable technical report alongside the friendly retry overlay.
  New **Copy Diagnostics** button in Settings → Device builds a report on demand (paired BT list, current device, last connect error, signal/battery, audio config) and pops the same dialog bypassing the cooldown.

## [1.1.1] - 2026-04-12

### Fixed

- **Android**: wizard appearing on every app launch — fixed by using `app_storage_path()` for a stable DB path instead of `/sdcard` (which fails under scoped storage).
  Old DB auto-migrated on first run.
- **Android**: wizard TextInput keyboard not appearing — replaced inline TextInput with a Popup-based flow that gets proper keyboard focus.
- **Android**: help section showing "Help file not found" — `.txt` files were excluded from the APK build.
- **Bluetooth**: "connected but no EEG data" — added actionable error messages, stale data auto-stop, and root-cause guidance (battery).
- **Bluetooth**: EBUSY connection errors on session restart — keep BT connection alive between sessions to avoid RFCOMM channel conflicts.
- **Bluetooth**: `EINPROGRESS` (errno 115) on Linux RFCOMM connect — socket timeout set to 30s before `connect()`.
- Stale data from previous session tricking signal check — reset sample state in `NeuroSkyStream.start()`.
- "Bad file descriptor" error spam on normal stream stop.
- Overlay and alert messages truncated on small screens — label auto-sizes to fit multi-line content.

### Added

- **Smart time formatting** throughout the app: seconds if < 1 minute, minutes if < 1 hour, hours otherwise.
- **Time Shamatha ≥ 90** stat — tracks time at high meditation quality regardless of user-set threshold.
  Displayed in session summary and diary.
- **Stale data detection**: session auto-stops after 10 seconds with no new EEG packets.
- **Low battery warning** infrastructure (TGAM hardware doesn't actually send battery code 0x01, but parser handles it if present).
- `tools/bt_test.py` — minimal RFCOMM + ThinkGear parser for BT debugging without Kivy/threading overhead.
- `tools/ble_battery_scan.py` — BLE GATT service enumerator (MindWave Mobile 2's BLE is iOS-only in practice).

### Changed

- Connection timeout increased to 30 seconds (was 20s); signal wait reduced to 8 seconds (was 20s).
- App exit no longer explicitly closes BT socket — kernel handles cleanup while BlueZ may keep the ACL link for faster next-launch reconnect.
- Battery and connection troubleshooting docs updated in user manuals (EN + UA) and in-app help files.
  NiMH rechargeable batteries are recommended; Li-ion 1.5V rechargeable should be avoided (voltage regulator masks low charge).

## [1.1.0] - 2026-04-12

### Added

- CSV export for session data (per-tick metrics) with Android MediaStore integration for saving to Documents folder.
- Help & Troubleshooting section in Settings, loaded from external `help_{lang}.txt` files (EN + UA).
- Session auto-stop at 3-hour limit with alert.
- 50/60 Hz power line noise detection on raw EEG waveform.
- Android storage permission request at runtime.

### Changed

- Graph buffer expanded to 2 hours / 3 hours max session.
- Threshold max raised to 180; presets updated to 50/80/100/130/160.

### Fixed

- Android storage permissions on API 30+ (MediaStore for export).
- Various ruff lint issues across the project (407 fixes).
- Accordion styling and layout warnings.

## [1.0.3] - 2026-04

### Fixed

- Windows CI build: `KIVY_DOC=1` to prevent GL init on headless runner.
- Windows build: manually construct Kivy data paths instead of relying on broken PyInstaller hooks.

### Added

- Auto-connect BT overlay with retry/cancel buttons.
- Logarithmic volume curve for white-noise feedback.
- Workflow dispatch with per-platform build picker.

## [1.0.2] - 2026-04

### Fixed

- Linux CI build: use system Python for `socket.AF_BLUETOOTH` support.
- Windows build: collect Kivy subpackages individually.
- YAML syntax in release workflow.

## [1.0.1] - 2026-04

### Added

- Windows build in CI/CD pipeline.
- Disclaimer and scriptures.ru attribution.

### Fixed

- Windows build: disable UPX, add `pywin32`, bundle app data.
- Remove hardcoded paths for GitHub publication.

## [1.0.0] - 2026-03

Initial public release.

### Features

- NeuroSky MindWave Mobile 2 support (Bluetooth Classic RFCOMM) on Linux, Windows, macOS, and Android.
- Real-time meditation (Shamatha) scoring based on EEG band powers.
- Mock EEG source for demo and development.
- SQLite storage for sessions, metrics, user profiles, and settings.
- History view with GitHub-style calendar heatmap.
- Diary detail view with notes, tags, mood rating, graph tabs (metrics / raw EEG / frequency).
- Settings: threshold, audio feedback, timer, custom formulas, theme selector (4 palettes).
- Audio feedback: white noise (log volume), tingsha bell (sinking), chime (subtle distraction), warble (disconnect alert).
- Power line noise detection at 50/60 Hz.
- Multi-platform builds (PyInstaller for desktop, Buildozer for Android).

[1.6.0]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.6.0
[1.5.0]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.5.0
[1.4.0]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.4.0
[1.3.0]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.3.0
[1.2.0]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.2.0
[1.1.1]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.1.1
[1.1.0]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.1.0
[1.0.3]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.0.3
[1.0.2]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.0.2
[1.0.1]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.0.1
[1.0.0]: https://github.com/kirill-levenets/eeg-meditation-trainer/releases/tag/v1.0.0