"""A session detail's Time at levels (#160): the time its scored value spent in each 10-point band from 80 up, from
the ticks its graphs and what-if load, in a section that folds away like Band Power and keeps its fold per profile."""
from kivy.uix.boxlayout import BoxLayout

from app.ui import session_detail_flow
from app.ui.detail_sections.levels import NOTHING_RECORDED, LevelsSection
from app.ui.theme import Divider, ThemedLabel
from app.ui.widgets.what_if import LOAD_FAILED, LOADING, NOT_REPLAYABLE
from tests._app import open_detail
from tests.test_session_detail_open import app  # noqa: F401  (fixture)


def _saved(app_, values: list[float], recorded: bool = True) -> int:
    """A session of these scored values, per tick; `recorded` as since per-tick scoring, else only its saved metric."""
    rows = [{"timestamp": t * 0.5, "shamatha_score": v,
             **({"score_key": "shamatha_score", "score_value": v, "score_target": 70} if recorded else {})}
            for t, v in enumerate(values)]
    sid = app_._db.checkpoint_session(None, {"duration": len(values) // 2, "threshold_used": 70,
                                             "score_metric_key": "shamatha_score", "user_id": app_._current_user_id,
                                             "session_name": "Levels sit"}, rows)
    app_._history.mark_dirty()
    return sid


def _cells(section: LevelsSection) -> list[list[str]]:
    """The table's lines as shown, the header first."""
    return [[label.text for label in reversed(line.children) if isinstance(label, ThemedLabel)]
            for line in reversed(section.table.children) if not isinstance(line, Divider)]


VALUES = [70.0] * 4 + [85.0] * 6 + [95.0] * 3 + [141.0] * 2  # 7.5 s; three ticks are 1.5 s, shown as 2s


def test_the_detail_shows_the_time_in_each_band_up_to_the_highest(fresh_app):
    sid = _saved(fresh_app, VALUES)
    open_detail(fresh_app, sid)
    levels = fresh_app._diary_screen.levels
    assert levels._holder.children == [levels.table]
    assert _cells(levels) == [["Level", "Time", "Share"], ["under 80", "2s", "27%"], ["80–89", "3s", "40%"],
                              ["90–99", "2s", "20%"], ["100–109", "0s", "0%"], ["110–119", "0s", "0%"],
                              ["120–129", "0s", "0%"], ["130–139", "0s", "0%"], ["140–149", "1s", "13%"]]


def test_a_session_saved_before_per_tick_scoring_uses_its_saved_metric(fresh_app):
    sid = _saved(fresh_app, VALUES, recorded=False)
    open_detail(fresh_app, sid)
    assert _cells(fresh_app._diary_screen.levels)[2] == ["80–89", "3s", "40%"]


def test_a_session_it_cant_score_says_why():
    section = LevelsSection(BoxLayout(orientation="vertical"))
    section.show_loading()
    assert section._placeholder.text == LOADING and section.loading
    section.show(None)  # a formula the replay can't rebuild
    assert section._holder.children == [section._placeholder] and section._placeholder.text == NOT_REPLAYABLE
    section.show_loading()
    section.show([])  # no ticks
    assert section._placeholder.text == NOTHING_RECORDED and not section.loading


def test_a_scoring_failure_says_so_in_both_the_what_if_and_the_levels(fresh_app, monkeypatch):
    def broken(*_a):
        raise ValueError("a row it can't score")

    monkeypatch.setattr(session_detail_flow, "scored_ticks", broken)
    open_detail(fresh_app, _saved(fresh_app, VALUES))
    d = fresh_app._diary_screen
    assert d.levels._placeholder.text == LOAD_FAILED and d.what_if._message.text == LOAD_FAILED


def test_the_folded_levels_are_saved_per_profile(app):  # noqa: F811
    a, _workers = app
    me, d = a._current_user_id, a._diary_screen
    other = a._db.create_user("other")
    a._db.set_user_setting(other, "use_mock", "True")
    assert not d.levels.collapsed
    d.levels.chevron.dispatch("on_release")  # "me" folds it
    assert d.levels.collapsed and a._db.get_user_setting(me, "levels_collapsed") == "True"
    assert d.levels._holder.parent is None  # detached: nothing hidden in place takes taps
    a._profiles.on_switch(other)
    assert not d.levels.collapsed  # the other profile's own state
    a._profiles.on_switch(me)
    assert d.levels.collapsed
