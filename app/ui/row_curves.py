"""The score curves of History's rows (#187): read off the main thread as rows ask for them."""
import threading

from app.crash_handler import report_soft_error
from app.logger import logger
from app.ui.app_context import AppContext

CURVE_POINTS = 40  # the parts a session is averaged over: one every 2-3 dp at the curve's width
CURVE_TOP = 130.0  # the value at a row's top, the same on every row with a target up to 100, so rows compare
CURVE_HEADROOM = CURVE_TOP / 100  # ... and this much over a higher target, or a session on it would be drawn at the edge


class RowCurves:
    """Reads each curve a row asks for and hands it to the list, the last asked first: after a long scroll those are the
    rows on screen."""

    def __init__(self, ctx: AppContext, session_list) -> None:
        self._ctx = ctx
        self._session_list = session_list
        self._lock = threading.Lock()  # over the two below
        self._asked: list[tuple[int, ...]] = []
        self._reading = False  # one reader at a time, for as long as there is something to read

    def read(self, session_ids: tuple[int, ...]) -> None:
        with self._lock:
            self._asked.append(session_ids)
            if self._reading:
                return
            self._reading = True
        threading.Thread(target=self._read_asked, daemon=True, name="RowCurves").start()

    def _next(self) -> tuple[int, ...] | None:
        with self._lock:
            self._reading = bool(self._asked)
            return self._asked.pop() if self._asked else None

    def _read_asked(self) -> None:
        while (ids := self._next()) is not None:
            try:
                curve = self._ctx.db.get_score_curve(ids, CURVE_POINTS, CURVE_TOP, CURVE_HEADROOM)
            except Exception as exc:  # noqa: BLE001 - its row stays without a curve, the others still get theirs
                logger.exception(f"Reading the score curve of sessions {ids} failed")
                self._ctx.on_main(lambda err=exc: report_soft_error(
                    "score_curve_failed", f"A row in History has no score curve: {err}\nTap the row to see its graphs."))
                continue
            self._ctx.on_main(lambda ids=ids, curve=curve: self._session_list.show_curve(ids, curve))
