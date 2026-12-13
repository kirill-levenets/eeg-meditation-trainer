"""Every `Icons` constant draws the icon it is named for: its codepoint is typed by hand, and the bundled font names
each glyph, so the name in the code and the glyph on screen are checked against each other."""
import pathlib

from app.ui.theme import Icons
from tests._font_glyphs import glyph_names

FONT = pathlib.Path(__file__).parents[1] / "app" / "assets" / "fonts" / "materialdesignicons-webfont.ttf"


def test_every_icon_constant_draws_the_glyph_it_is_named_for():
    names = glyph_names(FONT)
    constants = {key: value for key, value in vars(Icons).items() if key.isupper()}
    drawn = {key: names.get(ord(value)) for key, value in constants.items()}
    assert drawn == {key: key.lower().replace("_", "-") for key in constants}
