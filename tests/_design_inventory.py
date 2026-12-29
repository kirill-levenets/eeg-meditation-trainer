"""#182's inventory: what the design rules' tests (test_design_rules.py) find today. A fix removes its entry; nothing is
added but by a decision to leave a rule broken."""

# (text colour, surface, floor): the ratio where it is under the floor, in Dark Blue, Dark Green, Light Cream and Light
# Green; None where it holds.
LOW_CONTRAST: dict = {}

# (view, class, height in dp when under 48 else 0, whether narrower than 48 dp).
SMALL_CONTROLS: set = set()

# One-line texts with a capital inside that no name or acronym explains.
TITLE_CASE: set = set()

# Texts that fit their box at the Normal size and outgrow it at the largest (test_text_size.py): the Session header's
# thirds, which can't grow, under a headset's name and the longer meditation states.
OUTGROWN_AT_LARGEST: set = set()

# Texts cut to their width at the largest size that are whole at Normal (test_text_size.py), each a line that stays
# one line by design: a History row's stats line in Select mode (the rows are recycled at one height, the score curve
# and the checkbox beside it; the detail page shows it whole), the label filter's button (its width capped; the
# picker shows the name whole) and a session's label chip (never wider than its row; the label list shows it whole).
CUT_AT_LARGEST = {
    "20m 00s · Streak 4m 30s",
    "After a lon…",
    "A label far too long to fit on one chi…",
}
