"""The look the app's tables share (a session's band power and its time at levels): their cells' text and colours,
the gap between a row's cells, the rule between rows and the widths of the columns they have in common."""
from app.ui.theme import C, F, S, ThemedLabel, text_fills_box

CELL_GAP = S.GAP  # between a row's cells
LINE = 24  # dp a row of one line takes at the normal text size (F.box)
W_VALUE = 60  # dp of a value's column at the normal text size: the widest time, "59m 59s", or power, "999.99M"
W_SHARE = 48  # dp of the share's column: its header "Share" with the sort arrow


def table_cell(text: str, halign: str, header: bool = False, **kwargs) -> ThemedLabel:
    """A cell's text in its box: a header's in the secondary colour, a row's in the text colour."""
    cell = ThemedLabel(text=text, font_size=F.SMALL, color=C.TEXT_SECONDARY if header else C.TEXT, halign=halign,
                       valign="middle", **kwargs)
    text_fills_box(cell)
    return cell
