"""The session detail opened from History, a session's or a set's (#162): it shows at once from the rows History holds,
then its band totals and graphs load on a worker and fill in one section per frame (#59)."""
import threading

from kivy.clock import Clock

from app.crash_handler import report_soft_error
from app.logger import logger, timed
from app.metrics.formula_slots import session_formulas
from app.session.level_bands import band_times
from app.session.session_program import recorded_plan
from app.session.session_set import SessionSet, shared_formula_series
from app.session.what_if import join_ticks, scored_ticks
from app.ui.app_context import AppContext
from app.ui.detail_sections.graphs import detail_graph_data, steps_from_ticks


class SessionDetailFlow:
    """Opens a session's or a set's detail and fills it; a result for an earlier open, or for a detail no longer on
    screen, is dropped (`_detail_load`). A set's session opened from its detail goes back to the set."""

    def __init__(self, ctx: AppContext, diary_screen, history_screen, sm, graph_series) -> None:
        self._ctx = ctx
        self._diary_screen = diary_screen
        self._history_screen = history_screen
        self._sm = sm
        self._graph_series = graph_series
        self._detail_load = 0  # the session-detail open in progress; a result for an earlier one is dropped
        self._session_detail_back = "history"
        self._back_to_set: tuple[int, float] | None = None  # the set whose session is shown, and where it was scrolled

    def on_session_select(self, session_id: int) -> None:
        """A History row's session (#59): its title, stats and notes at once from the row History holds, so they can
        be read and edited at once; the band totals and graphs load on a worker and fill in, one section per frame."""
        self._back_to_set = None
        self._open_session(session_id)

    def on_set_select(self, set_id: int) -> None:
        """A History row's set: its numbers and sessions at once, the rest as a session's."""
        self._back_to_set = None
        self._open_set(set_id)

    def open_member(self, session_id: int) -> None:
        """A session of the set the detail shows: its own detail, whose Back opens the set again where it was."""
        d = self._diary_screen
        back = (d.shown_set.id, d.scrolled) if d.shown_set is not None else None
        if back is not None and self._open_session(session_id):
            self._back_to_set = back

    def on_diary_back(self) -> None:
        """Back to where the detail was opened from: History or another screen, or a session's set."""
        back, self._back_to_set = self._back_to_set, None
        if back is None or not self._open_set(*back):
            self._ctx.switch_screen(self._session_detail_back)

    def confirm_delete(self) -> None:
        """The detail's Delete: its session, or its set, through History's confirmations."""
        d = self._diary_screen
        if d.shown_set is not None:
            self._history_screen.confirm_delete_set(d.shown_set.id, self._deleted)
        elif d.session_id is not None:
            self._history_screen.confirm_delete([d.session_id], self._deleted)

    def _deleted(self, ok: bool) -> None:
        """What the detail showed is gone: back, its unsaved edits dropped with it."""
        if ok and self._sm.current == "diary":
            self._diary_screen.notes.forget()
            self.on_diary_back()

    def sets_changed(self) -> None:
        """The sets changed: the set on screen shows itself as it is now, where it was, or once it is gone, the detail
        goes back."""
        d = self._diary_screen
        if d.shown_set is not None and self._sm.current == "diary" and not self._open_set(d.shown_set.id, d.scrolled):
            self._ctx.switch_screen(self._session_detail_back)

    def _open_session(self, session_id: int) -> bool:
        session = self._history_screen.session(session_id)
        if session is None:  # not in History: nothing was tapped
            logger.warning(f"Session detail: session {session_id} isn't listed")
            return False
        self._open([session], None)
        return True

    def _open_set(self, set_id: int, scrolled: float = 1) -> bool:
        session_set = self._history_screen.session_set(set_id)
        if session_set is None:  # ungrouped meanwhile
            logger.warning(f"Session detail: set {set_id} isn't listed")
            return False
        self._open(session_set.members, session_set, scrolled)
        return True

    def _open(self, members: list[dict], session_set: SessionSet | None, scrolled: float = 1) -> None:
        """The detail on screen at once: a session's (its program's lines and threshold) or a set's; then its worker."""
        self._detail_load += 1
        token = self._detail_load
        d = self._diary_screen
        uid = self._ctx.user_id()
        first = members[0]
        program = "" if session_set is not None else first.get("session_program") or ""
        with timed("diary.open"):
            d.graphs.set_formula_names(session_formulas(first)[1])  # the legend's names from the first frame
            if session_set is None:
                d.show_session(first)
            else:
                d.show_set(session_set, scrolled)
            d.graphs.set_threshold(float(first.get("threshold_used", 50)))
            d.graphs.show_program(program)
            plan = recorded_plan(program)
            if plan is None and uid:  # the profile's own selection, whatever the last session showed
                self._graph_series.apply_saved(d.graphs.metrics, uid)
            d.graphs.show_program_lines(plan)  # the program's mark goes last: lines it still shows are never saved
            bv = {}
            if uid:
                bv = self._ctx.db.get_user_json_setting(uid, "band_breakdown_view", {})
            d.bands.set_view_state(bv.get("mode", "detailed"), bv.get("sort", "band"), bool(bv.get("desc", False)))
            if self._sm.current != "diary":  # a set's session, or the set again, keeps where the detail came from
                self._session_detail_back = self._sm.current
            self._sm.current = "diary"
        threading.Thread(target=self._load_detail, args=(token, members), daemon=True, name="DiaryLoad").start()

    def _load_detail(self, token: int, members: list[dict]) -> None:
        """Worker: the band totals (one query a session) first, then each session's metric rows, read once for the
        graphs and the formula replay, end to end for a set, built into each graph's data off the main thread; each
        result goes to _fill_detail as it is ready."""
        d = self._diary_screen
        what = f"session {members[0]['id']}" if len(members) == 1 else f"set of sessions {[m['id'] for m in members]}"
        try:
            with timed("diary.band_totals"):
                each = [self._ctx.db.get_session_band_totals(m["id"]) for m in members]
                totals = {band: sum(t[band] for t in each) for band in each[0]}
            self._ctx.on_main(lambda: self._fill_detail(token, [lambda: d.bands.show_totals(totals)]))
            with timed("diary.get_metrics"):
                rows_each = [self._ctx.db.get_session_metrics(m["id"]) for m in members]
            with timed("diary.compute_formulas"):
                replays = [self.compute_session_formulas(m["id"], m, rows) for m, rows in zip(members, rows_each)]
                series = shared_formula_series([r[0] for r in replays], [r[1] for r in replays])
            starts = [sum(len(rows) for rows in rows_each[:k]) for k in range(1, len(rows_each))]
            with timed("diary.graph_data"):
                data = detail_graph_data([row for rows in rows_each for row in rows], series, starts)
        except Exception as e:  # noqa: BLE001 - any failure: the sections say so, never "Loading…" for good
            logger.exception(f"Session detail load failed for {what}")

            def failed(err=e) -> None:
                d.show_load_failed()
                report_soft_error("session_detail_load_failed", f"The graphs of this page couldn't be read: {err}\nGo back and open it again.")

            self._ctx.on_main(lambda: self._fill_detail(token, [failed]))
            return

        def fill(section: str) -> None:
            if section == "metrics":
                d.graphs.set_formula_names(replays[0][2])  # the formula lines' names, before their graph
            d.graphs.fill(section, data)

        try:
            ticks = join_ticks([scored_ticks(m, rows, r[1]) for m, rows, r in zip(members, rows_each, replays)])
            steps_from_ticks(data, ticks)
            bands = band_times(ticks.values) if ticks is not None else None  # here: a 3 h session is 21,600 ticks
            scored = [lambda: d.set_what_if(ticks, members), lambda: d.levels.show(bands)]
        except Exception:  # noqa: BLE001 - a row it can't score must not take the graphs down with it
            logger.exception(f"Scoring the ticks failed for {what}")
            scored = [lambda: d.set_what_if(None, members), lambda: d.levels.show(None)]  # its data did load

        self._ctx.on_main(lambda: self._fill_detail(token, [*(lambda s=s: fill(s) for s in d.graphs.fill_order()),
                                                            *scored]))

    def _fill_detail(self, token: int, steps: list) -> None:
        """Run one step per frame, so no frame holds them all, while this open is the detail on screen: after Back,
        another tab or another session's open, the rest is dropped."""
        if token != self._detail_load or self._sm.current != "diary" or not steps:
            return
        steps[0]()
        if len(steps) > 1:
            Clock.schedule_once(lambda dt: self._fill_detail(token, steps[1:]), 0)  # 0 from a callback: next frame

    def persist_band_view(self, mode: str, sort_by: str, descending: bool) -> None:
        """Persist the diary band-table view (mode/sort) per user."""
        uid = self._ctx.user_id()
        if not uid:
            return  # silent-ok: view-pref persistence; no concrete user = nothing to save
        self._ctx.db.set_user_json_setting(uid, "band_breakdown_view", {"mode": mode, "sort": sort_by, "desc": descending})

    def compute_session_formulas(self, session_id: int, session: dict,
                                 rows: list[dict] | None = None) -> tuple[dict, dict, dict]:
        """The session's recorded formulas replayed from its band powers, over `rows` when already read: (evaluators,
        series, names), each by series key. Pure DB + compute, no Kivy — safe to call off the main thread."""
        evaluators, names = session_formulas(session)
        series = self._ctx.db.recompute_formula_series(session_id, evaluators, rows) if evaluators else {}
        return evaluators, series, names
