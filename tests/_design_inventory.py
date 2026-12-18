"""#182's inventory: what the design rules' tests (test_design_rules.py) find today. A fix removes its entry; nothing is
added but by a decision to leave a rule broken."""

# (text colour, surface, floor): the ratio where it is under the floor, in Dark Blue, Dark Green, Light Cream and Light
# Green; None where it holds.
LOW_CONTRAST: dict = {}

# (view, class, height in dp when under 48 else 0, whether narrower than 48 dp).
SMALL_CONTROLS: set = set()

# One-line texts with a capital inside that no name or acronym explains.
TITLE_CASE = {
    "+ Add Segment",
    "App Crashes",
    "Audio Feedback",
    "Band Power (whole set)",
    "Band Power (whole session)",
    "Connection Troubleshooting",
    "Copy Diagnostics",
    "Custom Formula",
    "Custom Formulas",
    "Dark Blue",
    "Dark Green",
    "Data Backup",
    "Developer Tools",
    "Dismiss & Exit",
    "Enable Distraction Chime",
    "Enable Sinking Alert Bell",
    "Enable Timer",
    "Gross Distraction",
    "Headset Marker",
    "Help & Troubleshooting",
    "Light Cream",
    "Light Green",
    "Line Width:",
    "Locked-Screen Sessions (Android)",
    "Longest Streak",
    "Marker Hotkey:",
    "Mode: Mock Data",
    "Mode: Real Device",
    "Mood Rating",
    "NS Attention",
    "NS Meditation",
    "Quick Start",
    "Rotate Screen (0°)",
    "Save Notes",
    "Saved Formulas:",
    "Saved Programs:",
    "Scan Paired Devices",
    "Scored Line Colours",
    "Sensor Contact",
    "Session Program",
    "Several Headsets",
    "Shamatha Score",
    "Stable Focus",
    "Show All",
    "Subtle Distraction",
    "Supported Devices",
    "Test Audio",
    "Text Size",
    "Threshold Used",
    "Time Above Threshold",
    "Time at Levels (session detail)",
    "Timer End Sound (optional)",
    "Try Another Threshold (session detail)",
    "Use Mock Data (off for a real headset)",
    "User Profile",
    "User Profiles",
    "name (default Custom 1)",
    "name (default Custom 2)",
    "name (default Custom 3)",
}

# Texts that fit their box at the Normal size and outgrow it at the largest (test_text_size.py): the Session header's
# thirds, which can't grow, under a headset's name and the longer meditation states.
OUTGROWN_AT_LARGEST: set = set()

# Texts cut to their width at the largest size that are whole at Normal (test_text_size.py), each a line that stays
# one line by design: a History row's title, stats and notes lines (the rows are recycled at one height, beside the
# rename and delete buttons; the detail page shows them whole), the label filter's button (its width capped; the
# picker shows the name whole) and a session's label chip (never wider than its row; the label list shows it whole).
CUT_AT_LARGEST = {
    "2026-10-01 07:30 - Mock",
    "2026-10-02 07:30 - Mock",
    "2026-10-03 07:30 - Mock",
    "Shamatha 70 · 20m 00s · Streak 4m 30s",
    "Shamatha 80 · 20m 00s · Streak 4m 30s",
    "Shamatha 90 · 20m 00s · Streak 4m 30s",
    "Calm start, drowsy after ten minutes.",
    "After a lon…",
    "A label far too long to fit on one chi…",
}
