# EEG Meditation Trainer - User Manual

> **Disclaimer:** This software is for educational and personal exploration purposes only.
> It is not a medical device and must not be used for medical diagnosis or treatment.
> EEG data from consumer-grade headsets is inherently noisy.
> Use at your own risk.

## Getting Started

### First Launch — Choose a Profile

When you open the app for the first time, it asks you to **create a profile or pick an existing one**: type your name and tap **Create**, or tap a profile that is already there (after restoring a backup, for example).
Your profile keeps your sessions and settings.

The app then looks for your headset among the phone's paired Bluetooth devices.
On Android 12 and later a card first says why Android is about to ask about nearby devices: **Continue** goes on to its question, **Not now** puts it off until you press **Start**.

- **One MindWave paired**: it is selected for you.
- **Several**: tapping **Start** opens Settings → Device so you can pick the one to use.
- **None**: tapping **Start** says so; pair your MindWave and tap **Retry**, or tap **Try a demo session** to see the app work without a headset.

A profile that already has a headset saved uses it straight away.
Each profile keeps its own headset: switching to a profile that has none saved never uses another profile's.
For a profile with none saved the app looks among the paired devices each time: one MindWave is selected for that profile, and with several **Start** asks which.
You land on the Session screen, ready to meditate.
On later launches the app restores your last profile and headset.

### Navigation

The app has three tabs at the bottom:

- **Session**: the live session, with its graphs and controls
- **History**: past sessions on a calendar or bar chart, and their list
- **Settings**: threshold and metric, programs, audio, formulas, device, display, profiles, backup and help

---

## Session

### Starting a Session

The button next to **Start** says what the next session runs: **Timer** with its length (`20 min`, or `No limit`), or **Program** with its length and its name.
Tap it to change that; the line under **Timer | Program** says what Start runs now, and moving between the two sides changes nothing by itself:

- **Timer**: tap a length, 5 min to 2 h, or **No limit**.
  For any other length up to 2 h move the slider (or −/+ by a minute) and tap **Set 35 min**.
- **Program**: tap one of your programs (see Programs), each shown with its length and a bar per segment, as wide as its time and as high as its target.
  **Manage programs in Settings ›** opens the list to edit them.

The one Start runs has a ring and a tick.
With a length set, or a program, the session stops and is saved at its end, and the session end sound plays.
Picking a length turns a program off, and picking a program turns the timer off; **Cancel** leaves it as it was.

Tap **Start** to begin; the app connects to your headset.
If none is selected yet, it first looks among the paired devices: one MindWave is used, several open Settings → Device to pick one, and none gets a message to pair it.

The **connection overlay** shows the progress:
- "Connecting to MindWave Mobile... Waiting for the headset, 25 s left", counting down from 30 s
- "Connected to MindWave Mobile", then "Waiting for EEG data..." or "Place sensor on forehead...", with the sensor's contact: no contact, poor, fair or good
- the session starts as soon as EEG data arrives

**Cancel** stops a connection attempt.
If it fails, the overlay says why, with **Retry** and **Close**.
When no headset was found at all, it also offers **Try a demo session**.

### Demo Session

A demo session shows the app without a headset: one session on a signal the app makes up.
Start it with **Try a demo session**, on the card Start shows when it finds no headset, or in Settings › Device.
It is for that one session: the next **Start** looks for your headset again.

- **DEMO** stands large behind the lines of its graphs, live and on its page in History.
- It is saved like any session, and its row in History starts with "Demo", whatever you name it.
- It counts in none of History's charts, averages and totals, and can't be put into a set with a headset's sessions.

Demo sessions you recorded before this version are marked the same way, and taken out of a set they shared with a headset's sessions.
The app can't tell the ones you had renamed, or recorded before sessions got names, from a headset's, so delete them if they shouldn't count.

### Tips

A new profile gets tips on the Session screen: a bubble that points at a control and says in a sentence or two what it is for.
They come one at a time, before, during and after your first sessions: **Start**, your target on the graph, the **Target** you can change, and what Start runs.
**Got it** closes a tip for good, and so does using its control; **More** opens the help on it, and Back returns to the session.

### During the Session

**Metrics / EEG signal** switches between two views without leaving the session:
- **Metrics**: the scores over time (Shamatha, Distraction, Sinking, etc.)
- **EEG signal**: the headset's own signal, 512 readings a second, and the power of the frequency bands under it, to check that the headset reads well

Each graph's title says what it shows: "Scores", "EEG signal", "Band power".

The **EEG signal** opens on the last 2 seconds, so single waves show, and a blink as one tall wave; a wild line means poor contact, a flat one poor contact or no data coming from the headset.
The **band power** graph draws Delta, Theta, Alpha, Beta and Gamma; its line list also has the headset's 8 bands (**Detailed**, or tick single ones).
Its axis is logarithmic, each 10 times one step up, as slow bands are often a hundred times stronger than fast ones.

The header shows the headset, the start and elapsed time, and the current state, colour-coded: green = Stable focus, yellow = Subtle distraction, red = Distraction, orange = Sinking, grey = Neutral.
- **Stable focus**: the Shamatha score is at or above your threshold and steady, and none of the states below fits.
- **Subtle distraction**: the score is at or above the threshold but has changed a lot over the last 20 seconds.
- **Distraction**: thoughts carry the mind away; the Distraction line is at 50 or more.
- **Sinking**: the mind is calm but losing clarity, on the way to drowsiness. It can feel pleasant and pass for meditation.
  The Sinking line is at 50 or more.
- **Neutral**: none of the others.

If several fit, the upper one shows.
In a program the threshold for these states is its first segment's target, to the end.

A marker before the headset's name shows its connection: a green dot while it is connected, between sessions too (the app keeps the connection for the next Start);
a red dot while a session records on it (a paused session shows green); an amber ring while a Start or a session connects or reconnects to it; a grey ring when it isn't connected.
With no headset selected the name is **No headset**; during a demo session it is **Demo**, with a grey ring: the app is connected to nothing.
When the metric the session is scored on (the one that drives the sound) holds at or above its target, the state turns into a bold badge on a green pill: **Shamatha** for the shamatha score, **On target** for another metric.
It reverts when you drop below (after a short delay, so it doesn't flicker) and goes out while the session is paused.

**Scrolling and zooming:** drag sideways on a graph to scroll back through up to 3 hours.
Pinch (Android) or the mouse wheel (desktop) zooms the time axis.
A graph's buttons sit over it: the list at the left picks which lines it shows; at the right are fit (a two-way arrow) and full screen (in full screen, the ✕ that closes it).
A drag that starts on a button still scrolls the graph.
**Fit** shows the whole session so far on the scores and the band power together and keeps up as it grows (the EEG signal has a window of its own and keeps only its last minute); its arrows then point inwards, and a tap goes back.
The threshold is a solid line in a colour of its own, with its value at its end.
The zoom remembered for your next session is the one you had before fitting.

### Markers

Tap **Mark** to draw a vertical line on the graph and tag a moment ("heard a noise", "deep moment").
Markers are saved with the session.

### Pause / Resume / Stop

The buttons follow the session: before it, **Start** and its length; while it runs, **Pause**, **Stop** and **Mark**; while it is paused, **Resume** and **Stop**.

- **Pause** stops recording until **Resume**; paused time doesn't count toward the duration, and the header reads **Paused**.
- **Stop** asks **"Stop session?"**: **Stop** saves the session, as the timer's end or a lost signal does; **Cancel** returns to it.
  The session goes on recording while the question is open, so **Cancel** loses nothing.

### Session End Summary

Every ending (Stop, the timer, a lost signal) shows the same **Session saved** card, titled with the session's name (date, start time and headset).
With the phone held sideways, the stats are on the left and the notes on the right:
- Duration, **Metric trained** (the one that drove the feedback sound, e.g. "Shamatha"; for a program, its name), **Average** (that metric's, over the session; none for a program) and **Threshold**, then Time above threshold and Longest streak.
  **Threshold** is e.g. "50"; "50 › 65" when you moved it during the session, its first and last value with more than three ("50 › … › 70"); "Per segment" for a program.
- A quick notes field: what you type is saved when the card closes, when you open another tab, or when the app goes to the background or closes ("Notes saved").
- **OK** closes the card.
- **Delete session** deletes the session for good, after a confirmation ("This can't be undone"); **Cancel** keeps it.

### Session Limit

A session stops and is saved at **3 hours**, with a message, and with the disconnect warble when that alert is on in Settings → Audio.
Start a new session to continue.

### Bottom stats toggle

The stats row under the graph follows the metric the session is scored on, the one the feedback sound follows.
**Live** shows its value now, the **Target** it is scored against (your threshold, or a program segment's target) and the current **Streak** above it.
**Avg** shows the numbers the end-of-session card will show: the **Average**, the time **On target** (above the threshold) and the **Best streak** (the longest).
In a program the row follows each segment's metric and target; its average is the running segment's (**Segment avg**), since segments can use different metrics, while the times are the whole session's.
Tap **Live** or **Avg** to switch; your choice is remembered.

**Setting the target.** In **Live**, tap the number under **Target** to set your threshold without going to Settings: pick a preset, or move the slider and tap **Set 85**.
It is the same threshold as in Settings → Threshold and metric.
With no session running it is the next session's; during one it applies at once.
A program sets its own targets, so with one loaded or running a message says so instead.

Distraction, Sinking and the NeuroSky values can be shown on the graph from its series list.

### Locked-screen sessions (Android)

You can start a session and lock the phone: the session runs on for hours, with a notification while it is active.
EEG processing, scoring and the feedback sound carry on with the screen off.
If the session ends unexpectedly (no EEG data for 10 seconds), a short warble plays so you notice; with **Warble for a lost connection** on, a dropped connection warbles too.

Some phones close background apps to save battery, notification or not: Huawei, Xiaomi, Samsung, OnePlus, Oppo, Vivo and others.
A locked session then ends early; what was saved up to the last minute is kept.
When you first tap **Start**, the app says what your phone needs, with buttons that open the phone's screens; **Start session** then begins the session, and **Cancel** asks again at the next Start:
- **Battery** asks Android to leave the app out of battery optimisation.
- On Huawei and Honor, **App launch** opens the phone's own setting, or its Battery screen where App launch is listed: set EEG Meditation to **Manage manually** with all three switches on.
- On other makers, **App info** opens the app's info, where its battery or background setting is.

Nothing changes unless you allow it there.
The same buttons are under Settings → Device → **Locked-screen sessions**.

### If the app crashes

A dialog shows the crash report.
Tap **Copy**, paste it into a new issue at `github.com/kirill-levenets/eeg-meditation-trainer/issues`, then tap **Close the app**.
On Linux the copy lasts only while the app is open, unless your desktop keeps clipboard history, so paste it first.

---

## History

The **Weeks** and **Days** switch at the end of the date row above the chart changes its view:

- **Weeks**: a GitHub-style calendar, each day coloured by its average Shamatha, from dim blue at 0 to bright green at 100 and over; the key over it shows the scale.
- **Days**: 14 bars, one per day, as tall as that day's average Shamatha on an axis of 0 to 100, or to 200 when a day shown is over 100; a day without sessions is a thin stub, so streaks and gaps show.

Each profile remembers the view.

**Earlier periods.** The dates above the chart show the period it covers, between **‹** and **›**, which move it a whole window back or forward (14 days in the bars, 18 weeks in the calendar).
A sideways swipe on the chart does the same (swipe right for earlier days).
It goes back as far as your first session and forward up to today; an arrow that can go no further turns grey.
Tap the dates to come back to today.
Both views show the same period when you switch, and the day you tapped stays selected whichever period is shown.
A day is picked when your finger lifts, so a swipe that starts on a day doesn't pick it.

The chevron right after the **History** title folds the chart and the totals away, so the session list takes the whole screen (handy with the phone held sideways); tap it again to bring them back.
A tapped day stays selected while folded, and each profile remembers whether it was folded.

As a long session list scrolls, a round arrow button at the bottom jumps the way the list is moving, to its top or its end; it goes shortly after the list stops.

### Labels

Labels group sessions however you like, such as Morning, Evening or After coffee: a session can carry several, and each profile keeps its own.
Each row shows its session's labels in a blue line under its stats.
**Label**, beside **Select** above the list, filters the page by labels: tick one or more labels in the list it opens (or **No label**, for sessions with none) and close it with **Done**;
the list, the chart and the totals then show only the sessions that carry any of them.
The button then shows the label's name, or how many are ticked, and the heading over the list names them ("Morning or No label"); open the list again to change the ticks, or tap **All sessions** to clear them.
The list shows how many sessions carry each label.
In selection mode, **Label N** puts a label on every chosen session, or takes it off when they all carry it: a tick marks a label all of them carry, a dash one some of them carry, and a name typed at the bottom adds a new label to them all.
There a label's pencil renames it, and its bin deletes it after a confirmation (its sessions stay).
A name a label already has (in any letter case) puts that label on them instead, and a short message says so; a name stops at 40 characters.
A session's detail shows its labels too (see Session detail).

### Totals

Under the chart (beside it with the phone held sideways), a table sums your sessions for the **day**, its **week** (Monday to Sunday, as in the calendar) and its **month**, for today or the day you tapped, and for **All time**:
- **Total**: how long you meditated.
- **On target**: time at or above the threshold, each session against its own target (a program's segments, or a threshold you moved, included).
  Sessions recorded before the app saved their scored metric count it on Meditation.
- **Best streak**: the longest unbroken run above the threshold in any one session of the period.

A period without sessions shows "–".
Demo sessions are not counted.

### Day Filter

In either view, tap a day (cell or bar) to list only its sessions and see its totals.
Tap it again, or **Show all**, to list every session and go back to today's totals.

### Session List

Each row shows:
- a colour mark for its score
- **date and start time**, e.g. "Sat 26 Sep · 14:30", with the year when it isn't this one
- the **duration** and the **longest streak** above the threshold, e.g. "25m 00s · Streak 4m 30s" (a streak of 0 is left out), after "Demo" for a demo session.
  A session scored on another metric than Shamatha, or a program session, ends with its name: "25m 00s · Streak 52s · Evening".
- a small **curve** of the score through the session, over a thin line at its threshold, which steps where a program's target changes.
  Rows with a threshold up to 100 have the same scale, so you can compare them; with a large text size on a narrow phone a row may have no room for it.
- a **number**: the session's average score, or for a program, whose segments can use different metrics, the share of the time on target ("35%")
- the **name** you gave the session, its labels, and the first line of its **notes**, if any

Sessions recorded before the app saved their scored metric show their Shamatha: its average and its curve, with no threshold line and no streak.
Long names and notes are cut with "…" to fit.
The headset's name is on the session's own page.
Tap a row to open the session, where you can rename and delete it.
**Delete it from the list:** drag its row to the left, by a finger or the mouse, and tap the bin that shows under it.
The app asks first, since it can't be undone; for a [set](#session-sets) it asks whether to ungroup it or delete its sessions.
A tap on the row, a tap elsewhere, a scroll or another row's swipe closes it again.
In selection mode rows don't swipe.
With no sessions yet, a button there opens the Session screen.

**Share several sessions:** tap **Select** (right of the list's heading) to enter selection mode, tap rows to tick them (or **Select all**), then **Share N**.
They become one **ZIP** with a CSV per session, through the same dialog as [one session's](#sharing-a-session); a single ticked session is its CSV alone.
The ZIP's name carries the profile and the time it was made (`eeg_sessions_<profile>_2026-12-10_21-30.zip`); each CSV in it is named as one shared alone.
**Cancel** leaves selection mode.

**Delete several sessions:** in selection mode, **Delete N** deletes the chosen sessions after one confirmation that says how many and over which days.
It can't be undone.
The list keeps your place, and selection mode ends once they are deleted.

A session still running isn't listed in History; it appears there once it ends.
Deleting the session the Session screen still shows clears it from there too.

### Session Detail

Tapping a session opens it at once, at its title: its stats and notes are there straight away, and the band power, the time at levels and the graphs show "Loading…" until their data is in.
Under its date, time and name, it shows Duration, **Metric trained**, **Average** and **Threshold** as the Session saved card does, then Time above threshold, Longest streak and Mood.
Sessions recorded before the app saved their scored metric show **Average Shamatha** and **Threshold used** in place of Metric trained, Average and Threshold.
The **pencil** beside the title renames the session: you edit the name, the date and time stay.
Under the stats come three graph tabs (the Metrics legend marks the scored series with **»**), then **Try another threshold**, **Time at levels**, **Band power (whole session)**, and the notes, labels and mood:
- **Metrics**: all computed metrics; the threshold line steps, with each level's value on it, where the threshold changed (a moved slider, a program's segments)
- **EEG signal**: a waveform rebuilt from the stored band powers, as a session keeps no signal of its own; its title says so
- **Band power**: the band powers over time

The fit button over a graph (a two-way arrow) shows the whole session on its scores and its band power together (the EEG signal holds only the session's last minute, and fits to it alone);
tap it again to go back to the window you had.
It stays on as you open other sessions, and pinching or the mouse wheel zooms on from there.
Zooming a session's graphs doesn't change the Session screen's, and the reverse.
Past an hour the time axis reads hours (1:15:00).

**Try another threshold** (under the graph) shows what Time above threshold and Longest streak would have been at another threshold.
Move the slider (or −/+ by 5): both are recalculated from the session's own recorded data, and the Metrics graph's threshold line moves with it.
**Reset** goes back to the session as recorded; the line under the title says what that was ("Recorded at 70", or "70 › 85" when the threshold was moved during it).
One threshold applies to the whole session.
A **program** session gets one slider per segment instead, each titled with its number, metric and recorded target and followed by that segment's own time above threshold and streak.
The **Whole session** totals come after them; a streak running from one segment into the next counts there as one, as it did live.
Moving a segment's slider changes only that segment (and the totals) and only its part of the graph's line.
It's only a view: nothing about the session changes, and reopening it starts as recorded again.
The chevron right after its title folds it away (Reset stays beside it); each profile remembers that.

**Labels** shows the session's labels as chips; tap one, or **+ Label**, to open the label list, where a tap puts a label on the session or takes it off, at once.
Tags typed into earlier versions' Tags field became labels, split at the commas.
**Mood** rates the session from 1 (low) to 5 (high): tap or drag the slider.
A session you haven't rated reads **Not rated**, and its slider has no knob until you touch it.
The notes and the mood are saved as you leave the session (**Back**, another tab, the app going to the background), with a short "Notes saved"; leaving without a change writes nothing.

**Band power (whole session)** is a sortable table of each band's share of the session's total power, as a coloured bar and a percentage: a quick read of where your brainwave energy was concentrated.
**Detailed / Grouped** switches between the 8 bands and 5 grouped ones (Alpha = Alpha 1 + Alpha 2, Beta = Beta 1 + Beta 2, Gamma = Gamma 1 + Gamma 2).
Each band's frequency range, as the headset measures it, is in a small line under its name:
Delta 0.5–2.75 Hz, Theta 3.5–6.75, Alpha 1 7.5–9.25, Alpha 2 10–11.75, Beta 1 13–16.75, Beta 2 18–29.75, Gamma 1 31–39.75, Gamma 2 41–49.75 Hz.
A grouped band shows the span of its two (Alpha 7.5–11.75, Beta 13–29.75, Gamma 31–49.75 Hz).
These are the ranges [the headset's maker documents](http://developer.neurosky.com/docs/doku.php?id=thinkgear_communications_protocol), and they leave seven small gaps:
four between the groups (2.75–3.5, 6.75–7.5, 11.75–13 and 29.75–31 Hz) and three inside them (9.25–10, 16.75–18 and 39.75–41 Hz).
Tap a column header to sort by it (tap again to reverse).
Each profile remembers the view and the sort.
It starts folded: the chevron right after the **Band power** title opens the table and folds it away again, and each profile remembers which.

**Time at levels** is how long the score the session was scored on (the one Time above threshold measures) stayed in each 10-point band: **under 80**, **80–89**, **90–99** and so on up to **200 and over**, with each band's share of the session.
The times add up to the session's recorded time and the shares to 100%, give or take rounding; bands above its highest score are left out.
In a program whose segments train different metrics, each tick counts with the metric it was scored on.
A session whose custom formula can't be rebuilt says it can't be replayed, as Try another threshold does.
Its chevron folds it away like Band power's; each profile remembers whether it was folded.

**Share session** makes a file of it ([Sharing a Session](#sharing-a-session)).

**Delete session**, under Share session, deletes it for good after a confirmation, and returns to History.

### Session Sets

A set puts several sessions on one row, such as one sit broken by a reconnect or a morning's three short sits; the sessions themselves stay as they are.
In selection mode, tick two or more sessions and tap **Make a set**: they become one set ("Made a set of 3 sessions").
Ticking a set's row ticks all its sessions, so **Make a set** with a set and other sessions ticked adds them to that set, and with two sets ticked merges them.
A session is in one set at most, and a set holds either demo sessions or a headset's, not both.

A set's row starts at its first session's date and time and shows how many sessions it holds, and its name once you give it one.
It adds its sessions up: their total time, the longest streak in any one of them, their curves one after another and their average (weighted by length);
when they were scored on different metrics it says **Mixed** and shows the share of the time on target instead of an average.
The label filter and a picked day show a set when any of its sessions passes them, with all its sessions; the totals still count each session once.
In selection mode **Share N**, **Label N** and **Delete N** act on a set's sessions.

Tapping a set opens it like a session; the pencil beside its title names it.
Its stats are its sessions' total Duration, how many **Sessions** it holds, its **Metric trained** (**Mixed** with **Threshold Per session** when they differ), Time above threshold and its longest streak; a set has no notes, mood or labels of its own.
Under **Sessions in this set**, tap a session to open it (**Back** returns to the set where you left it), or **Remove** to take it out of the set after a confirmation; it isn't deleted, and a set left with one session is ungrouped.
**Ungroup the set** ends the set and keeps its sessions.
**Delete set** asks what to delete: **Ungroup** puts its sessions back on rows of their own, **Delete N** deletes the sessions themselves (it can't be undone).
Its graphs show its sessions one after another, a dashed vertical line where the next one starts, and the whole set however long it is; a custom formula's line shows only when every session recorded the same formula.
**Try another threshold** gets a slider per session (per segment for a program session), titled with its number, start time, metric and recorded target, then the **Whole set** totals; a streak never runs from one session into the next.
**Share set** makes a ZIP with a CSV per session, named by the first one's start (`eeg_set_<profile>_2026-12-10_07-05.zip`).

### Sharing a Session

**Share session** on its page, **Share set** on a set's and **Share N** in selection mode open one dialog:

- **The file's name**, which you can change; it says whose session it is and when it started: `eeg_session_<profile>_2026-12-10_07-05.csv`.
- **Include notes, mood and labels**: turn it off to keep them out of a file you send to someone; it is on each time you open the dialog.
- On Android, **Send…** opens the phone's share menu (Telegram, Viber, email, a cloud drive, whatever you have installed), and **Save** only saves; either way the file is kept in `Documents/EEGMeditation/`.
- On a computer you pick the folder (it opens on your Documents) and tap **Save**.

A name already there gets a number (`… (1).csv`), and after **Save** a short message names the file.
A message also says how many of the sessions had nothing recorded and are not in it.

The file is plain text (CSV) that any spreadsheet opens.
Its first ten rows say what the session was: Profile, Date, Name, Demo (Yes or No), Duration, Metric trained, Threshold, Mood, Labels, Notes.
Threshold lists every target in order when you moved it ("70, 85"), and a program's segments ("5 min Shamatha at 50; 10 min Calm at 60"); Metric trained is empty for a session recorded before the app saved it.
After an empty line comes the table: a row per reading, with every band, metric and marker, and a column for each custom formula the session used, under its name.
Each row also says what it was scored on: `score_key` (the metric's column), `score_value` (its value) and `score_target` (the threshold in force); these are empty for sessions recorded before the app saved them.

If Excel puts everything into one column, open the file through **Data › From Text/CSV**: with some regional settings it expects semicolons.

---

## Settings

Settings is a list of sections: tap a section's header to open or close it.
The sections stand in groups, what is changed most often first: **Practice**, **Headset**, **Appearance**, **Profile and data** and **Help**.
When the list runs longer than a screen, a round arrow button shows while it scrolls and jumps to its top or its end, as in History.

### Threshold and metric

- A slider from 20 to 180 (−/+ by 5), with presets 50, 80, 100, 130 and 160; the same threshold as the Session screen's **Target**.
- It sets the threshold line on the graphs, the time above threshold and the feedback sound's target.
- Moving it during a session changes the threshold once the slider stays put for half a second (a drag is one change, at the value it stops on).
  The feedback sound, Time above threshold, Longest streak and the on-target badge (**Shamatha** or **On target**) follow it, and the graph's threshold line steps at the change, live and later in History.
  The session keeps each threshold it ran with.
- With no session running, a new threshold clears the last session from the Session screen (its graphs, numbers, timer and state; it stays in History) and shows the new line.
  With a program picked the program sets the targets, so moving it changes neither: the line stays at the program's first target, which the next session starts with.
- During a program session the segments set the targets, so the threshold is locked until it stops: the slider, −/+ and presets are dimmed and don't move, and touching them shows **Session in progress** with the reason.
- **Time above threshold** and **Longest streak** are measured on the **Metric to train** below, the one that drives the feedback sound; the live graph's legend marks it with **»** when its line is shown.
  Each session records the metric it was scored on; sessions recorded before the app did that were measured on Meditation.
- **Metric to train**: Shamatha, NeuroSky meditation, NeuroSky attention or Custom formula, which of the three picked with the **1**, **2**, **3** buttons.
  If that slot has no valid formula, Shamatha drives the sound.
  While a session runs or connects, this choice and the formula in the selected slot are locked: a session is scored on one metric from start to stop.
  The other formula slots and the threshold stay editable.
  A program session, scored on its segments' metrics, leaves the metric and the slots free (its threshold is locked, see above).

### Programs

A program splits a session into parts, its **segments**, for example 5 minutes easy, then 15 minutes harder: each has its own length, target and sounds.
Settings → Programs lists yours, each with its length and a bar per segment; the one Start runs says **Start runs this program**.
Choose the one to run on the Session screen, beside **Start** (see Starting a Session).
Each profile has its own programs, up to 20.

Tap a program to open its page, or **+ New program** to make one.
Every change is kept as you make it, so there is nothing to save:

- **Name**: type another one; a name that is empty or another program's isn't kept, and the page says why.
- **Segments, in order**: a row each, with its length, metric, sounds and target; **Total** sums their lengths.
  Tap one to edit it, or **+ Add segment** for one more at the end.
- **Duplicate program** makes a copy and opens it, to try a change without losing the original.
- **Delete program** deletes it at once; **Undo**, on screen for 8 seconds, brings it back.
  If Start ran it, Start runs the timer from then on, and the message says so.

A new program left without any change isn't kept.

**A segment** has, each in its own field:

- **Length, minutes**
- **Metric to train**: what drives the feedback sound and is scored: Shamatha, Meditation, NeuroSky attention, NeuroSky meditation or any formula saved in Settings → Custom formulas
- **Target**: its threshold, usually 50 to 160
- **Sound while it runs**: **Usual sound** (the one set in Settings → Audio), **Rain**, **Tone** or **Custom file...**
- **Sound when it ends**: **Chime** or **Warble**; the last segment ends with the session's end sound
- **Place**: the arrows move it earlier or later in the program

**Done** keeps the segment, **Cancel** leaves it as it was, and **Delete segment** removes it, with **Undo**; a program keeps at least one.

If you used programs before, everything you had is there: a program you had changed without saving is kept beside the saved one, as "\<name\> (edited)".

**During a session:**

- The timer runs for the program's total length; at its end the session stops with the session end sound (Settings → Audio).
- A change to the program, or deleting it, applies from the next Start: the session keeps the program it started with.
- The metrics graph shows the program's lines: each segment's metric or formula.
  Other lines are hidden while it runs (switch any back on in the series list; that isn't saved).
  When it stops, its graph stays on the Session screen until the next Start; what you switch in the series list then is saved for your next sessions with the timer.
  With a program picked the Session screen shows its lines before Start too, and the threshold line is the first segment's target.
- A formula with an error (one saved before Save checked it) can't run: its segments use Shamatha, and a message at the start names it.
- At each boundary the ending segment's end cue plays, and the target, the scored metric and the feedback sound switch to the next segment's.
  Time above target counts against each segment's own target.
- The legend marks the active segment's metric in bold with **»**.
- A stepped threshold line follows each segment's target, on the live graph and in the session's detail.
- In History a program session's detail shows the lines the Session screen showed while it ran, the formula lines too (**Program: \<name\>**), each segment's line coloured as it was during the session;
  a simple session opened next shows your own series again.

### Audio

- **Feedback sound** (below the threshold): its button opens a picker:
  - **Off**: no sound below the threshold
  - **Rain** (default): rain / white noise
  - **Tone**: a built-in harmonic drone (a note and its fifth); no file needed
  - **Custom file...**: an audio file of your own (wav, mp3, ogg, flac, m4a), picked in a file browser (on Android, the system's file picker); the button then shows it.
    On Android the app keeps its own copy, so moving or deleting the original doesn't affect it.
    The file loops, its volume following the metric as Rain's does.

  This sound is loudest when you are far below the threshold and fades to silence as you reach it.
- **Reward sound (above threshold)**: a second sound, **silent until you cross the threshold**, that then fades in and grows the further above it you go (full at +30 points).
  Default **Off**.
  It offers Off, Rain, Tone and Custom file... as above, plus **Crickets**:
  a soft chirp about once every 10 seconds instead of a continuous sound, a "still here, doing well" cue while you hold above the threshold; like the other reward sounds, it grows louder the higher you go.

  Use it for a positive cue that builds as you deepen.
  The two sounds cross-fade at the threshold; set either to **Off** for silence on that side.
- **Session end sound (timer or program)**: its button picks **Default bell** or **Custom file...** (a file of your own, picked the same way as a custom feedback sound); the button then shows the file.
  **Test** plays it.
  A sound picked during a session rings from the next session; the running one ends with the sound it started with.
  While it rings, other apps' audio is lowered (a session with a feedback sound has already paused it).
  If the app can't play the file, the session ends with the default bell, and **Test** says so.
- **Test audio** plays the reward sound (Crickets included), then the feedback sound rising and falling, the bell, the chime and the warble.
  It is refused during a session (stop it first), and starting a session ends a test still playing.
- **Bell for sinking**, **Chime for subtle distraction** and **Warble for a lost connection** turn those alerts on (all off by default).
- The volume rises on a log curve: quickly at first, then flattening (max 0.3).

### Custom formulas

A custom formula is a metric of your own, made from the bands and scores.
There are three slots (**Formula 1**, **2** and **3**), each with:

- **name**: the label of its series on the graphs and in a session's detail
- **formula**: a formula of band powers, normalized bands, computed metrics and math functions, with `avg(expr, N)` for a moving average
- **Apply**: uses it in your sessions and shows its line on the graph (an empty one takes the line off); a status line says so or shows the error, and a formula with an error leaves the slot as it was.
  Applied while a finished session is still on the Session screen, its line is on the graph from your next session with the timer: the finished one keeps the lines it recorded
- **Save**: keeps it in **Saved formulas**, to apply later or to train on in a program, under the slot's name; a formula with an error isn't saved, and the status line shows the error;
  a name already there asks before overwriting that formula, as saving a program does

**Saved formulas** are below the slots: tap one to put it into the first empty slot (Formula 1 when all three are in use), or its bin to delete it (after a confirmation).
A saved formula with an error (one saved before Save checked it) can't go into a slot, from this list or through **Choose…**: the slot and its fields stay as they were, and a message says why.
**Export to .txt** writes the saved formulas, one per line, to `Documents/EEGMeditation/eeg_formulas_<profile>_2026-12-10_21-30.txt` (on a computer, `EEGMeditation` in your Documents folder), and a short message says where.
Exporting again keeps the earlier file; one exported in the same minute gets a number.

To put a saved formula into a slot without opening Settings, tap **Choose…** on that slot's row in the live metrics graph's series list.
Settings → Threshold and metric picks which slot drives the feedback sound.

All three formula series share one Y-axis (0–200, reference line at 100), so keep their values in a range comparable to the other metrics.

A session's detail **replays the formulas that were active during it**: it recomputes them from the stored band powers, so you see the names and values you saw live.

### Device

- The connection status and the selected headset.
- **Scan paired devices** lists the paired Bluetooth devices, each with its name and address: every MindWave has the same Bluetooth name.
  When there is no MindWave among them, it says where to pair one.
- Tap a device to use it.
  The row of the headset in use is filled, and the connected one shows a Bluetooth sign.
  You can't switch headsets while a session runs or connects.
- **Name a headset**: tap the pencil on its row, type a name and tap **Save** (or Enter).
  The name is the same for every profile on the phone and shows in the device status, on the Session screen and in the names of new sessions.
  Leave it blank to go back to the Bluetooth name.
- **Try a demo session** starts one session without a headset (see [Demo Session](#demo-session)).
- **Locked-screen sessions** (Android): whether battery optimisation applies to the app, with the buttons that open the phone's settings (see Locked-screen sessions above).
- **Show diagnostics** opens a report on the app, the headset and the paired devices, to read first; **Copy** copies it, to paste where you ask for help.

### Display

- **Theme**: **Dark blue** (the default), **Dark green**, **Light cream** or **Light green**; it applies at once.
- **Text size**: **Normal**, **Large** (125 %) or **Larger** (150 %), for every text in the app; it applies at once.
- **Scored line colours**: how the line of the metric you train on is coloured on the graphs (the Session screen's, and a session's in History).
  **Mono** gives it its own colour; a gradient colours it by its value from 0 to 200: **Blue › Red** (the default), **Viridis**, **Plasma**, **Turbo**, **Red › Green** or **Mirrored** (the rainbow from violet at 0 to red at 100 and back to violet at 200, so the colour shows how far a value is from 100).
  A gradient keeps every part of the line readable on the current theme.
  In a program each part of the graph colours the line its segment trained, and a new segment leaves what is already drawn as it was.
  It applies at once.
- **Line width**: a slider from 0.5 to 4.0, with presets.
- **Rotate screen** (desktop): each tap turns the screen 90° (0, 90, 180, 270).
- **Marker hotkey** (desktop): the key that places a marker.

### User profile

- The current profile shows at the top.
- **Existing profiles** are listed above the name field: tap one to switch to it.
  A short message at the bottom of the screen names the profile you tapped, the current one too.
- The current profile's first letter shows in a coloured circle at the top right of every screen, each profile in its own colour.
  Tap it, on any screen, to open this section: to switch to another profile or add one.
- Type a new name and tap **Create** to add a profile.
- If the name already exists, two buttons offer **Use existing** (switch to that profile) or **Change name** (back to the field).
  Names are unique and case-sensitive.
- Each profile has its own sessions, settings, programs and formulas.
  The bin on a row deletes that profile, with all its sessions and settings, after a confirmation that says how many sessions go.
- Switching profiles is refused while a session runs or connects ("Session in progress"): the session keeps the settings it started with.
  Stop it first.
- Switching to another profile clears the last session from the Session screen (it stays in History); if its Session saved card is still open, it closes and keeps the notes you typed.

### Data backup

Settings → **Data backup** saves a copy of your sessions to a file and restores it later.

- **Backup database** saves your current settings, then writes a transaction-safe copy of the whole database (all profiles).
  The suggested file name carries the profile name and the date and time, e.g. `eeg_backup_Anna_2026-09-29_17-49.db`; a name already there gets a number.
  You choose where: on Android in the system's save dialog (Downloads, Documents, a cloud drive...), on desktop in a file dialog that starts in your Documents folder.
  A short message names the file saved.
- **Restore database**: pick a backup file.
  On desktop the dialog starts in your Documents folder; when the app's own folder holds backups saved there by an earlier version, a button shows them.
  The database in use isn't offered: it is no backup of itself.
  The app checks it (a SQLite file with `users` and `sessions` tables), asks you to confirm, then replaces the database and exits; relaunch it to see the restored history.

Before restoring, know that:
- Restore replaces the **entire database, all profiles** on this device, not just the current one, and can't be undone: use Backup first if you want to keep the current state.
- A backup holds only the database.
  **Custom sound files** (feedback, reward, session end) are referenced by their path and are **not** included, so on another device those paths may not resolve.

A message that some of what you typed in is damaged names what couldn't be read: programs, saved formulas, the formulas in use or the headset names.
What can be read stays in Settings, and the damaged data is kept in the app's data, so a database backup holds it too.

### Help & troubleshooting

The last row of Settings opens the in-app help: a list of topics, from a quick start to connection troubleshooting, each on a page of its own.
Back returns to the list, and from the list to Settings.
On Android it shows in the phone's language: Ukrainian on a phone set to Ukrainian, English otherwise.
On a computer it follows the `LANGUAGE` or `LANG` setting (Linux); the Windows and macOS builds show English.

---

## Connection Troubleshooting

If your headset won't connect:

1. **Check the battery**: the most common cause of connection problems.
   Replace the AAA battery if the headset connects but no EEG data comes (see 7).
   NiMH rechargeables (1.2 V) are recommended; ignore the red LED, which is calibrated for 1.5 V alkaline.
   Avoid 1.5 V Li-ion rechargeables: their voltage regulator masks a low charge and causes silent failures.
2. **Check Bluetooth**: on, on your phone or computer, with the headset paired in the system's Bluetooth settings.
3. **Clean the sensors**: wipe the forehead sensor and ear clip with an alcohol pad.
4. **Reset the pairing**: remove the headset from the Bluetooth settings, then pair it again (this fixes most issues).
5. **Close other Bluetooth apps**: only one app at a time can hold the RFCOMM connection.
6. **Restart the headset**: turn it off, wait 5 seconds, turn it on.
7. **Connected but not streaming** ("No EEG data received"): the headset connects but no EEG data comes.
   This almost always means a weak battery: the Bluetooth radio needs less power than the EEG chip, so the headset can connect while its EEG processor can't start.
   Replace the battery.
8. **Test with the manufacturer's app**: if it can't connect either, the headset may be faulty.

### Supported Devices

Any headset with a NeuroSky TGAM module and Bluetooth Classic:
- NeuroSky MindWave Mobile / Mobile 2
- BrainLink SE / Lite / Pro
- MindLink Brainwave
- Sichiray headsets

**Note:** Bluetooth Classic (RFCOMM) only; BLE headsets are not supported.

### Sensor Contact Tips

For good EEG signal quality:
- Clean your forehead (remove oil and sweat).
- Wipe the sensor pads with alcohol.
- Press the sensor firmly against the skin.
- Keep hair from under the sensor.
- While connecting, the overlay shows the sensor's contact; its quality number runs from 0 (perfect) to 200 (no contact).

---

## Tips

- **Try a demo session first** (Settings › Device) to learn the app before connecting a headset.
- **Set your threshold** by experience: beginners 40–60, experienced 80–130.
- **Use markers** to note significant moments during practice.
- **Write quick notes** on the Session saved card right after a session.
- **Review the calendar** to track your consistency over weeks.
- **Try custom formulas** to experiment with other metrics.
- On Android the screen stays on during a session.
- All settings are saved per profile and restored on the next launch.
