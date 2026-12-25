"""The session detail's band power: the per-band totals over the whole session, in a section that folds away."""
from app.ui.detail_sections.fold_section import FoldSection
from app.ui.hooks import Hook
from app.ui.widgets.band_totals import BandTotalsView


class BandSection(FoldSection):
    """Band Power (whole session), folded until the user opens it; a change of the table's view is reported through
    `on_view_change`."""

    on_view_change = Hook()  # (mode, sort_by, descending): the app keeps it per profile

    def __init__(self, layout) -> None:
        self.totals = BandTotalsView(on_change=lambda mode, sort_by, desc: self.on_view_change(mode, sort_by, desc))
        super().__init__(layout, "Band Power (whole session)", self.totals)
        self.set_collapsed(True)

    def set_view_state(self, mode: str, sort_by: str, descending: bool) -> None:
        """The profile's view of the table (mode, sort), before its totals arrive."""
        self.totals.set_view_state(mode, sort_by, descending)

    def show_totals(self, totals: dict[str, float]) -> None:
        self.totals.set_totals(totals)
        self._show_body()
