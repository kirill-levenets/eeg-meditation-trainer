"""Not a scene: renders the video's cards as stills in the app's palette and fonts (the title, the headset steps one
row more per still, the closing card) to OUT/card_*.png. Run through run_scene.sh with NO_RECORD=1."""
import guard  # noqa: F401  (first: the isolation checks)

# isort: split
import os
import sys

import scene
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp
from kivy.uix.widget import Widget
from texts import t
from tool_log import tool_log

from app.ui.theme import C

log = tool_log("cards")
W, H = scene.WIDTH, scene.HEIGHT
# Material Design Icons code points, from the app's bundled font.
MEDITATION, BATTERY, WATER, HEAD, POWER, BLUETOOTH, DOWNLOAD = (
    "\U000F117B", "\U000F0079", "\U000F058C", "\U000F135F", "\U000F0425", "\U000F00AF", "\U000F01DA")
STEPS = [(BATTERY, "card.battery"), (WATER, "card.skin"), (HEAD, "card.wear"), (POWER, "card.power"),
         (BLUETOOTH, "card.pair")]


def texture(text: str, size: float, color, bold: bool = False, width: float | None = None,  # noqa: PLR0913 - CoreLabel's own options
            font: str = "Roboto", align: str = "center"):
    label = CoreLabel(text=text, font_size=dp(size), color=tuple(color), bold=bold, font_name=font,
                      text_size=(width, None), halign=align, line_height=1.15)
    label.refresh()
    return label.texture


class Card(Widget):
    """One card drawn on the canvas: blocks of text and icons placed from the top down."""

    def __init__(self, **kwargs) -> None:
        super().__init__(size=(W, H), **kwargs)
        self.y_cursor = H

    def start(self) -> None:
        self.canvas.clear()
        with self.canvas:
            Color(*tuple(C.BG))
            Rectangle(pos=(0, 0), size=(W, H))
        self.y_cursor = H

    def put(self, tex, x: float | None = None, gap: float = 0.0) -> float:
        """Place a texture below the last block (centred unless x is given); returns its bottom."""
        self.y_cursor -= gap + tex.height
        with self.canvas:
            Color(1, 1, 1, 1)
            Rectangle(texture=tex, size=tex.size, pos=(x if x is not None else (W - tex.width) / 2, self.y_cursor))
        return self.y_cursor

    def rule(self, gap: float) -> None:
        self.y_cursor -= gap
        with self.canvas:
            Color(*tuple(C.TEXT_MUTED))
            Line(points=[W * 0.3, self.y_cursor, W * 0.7, self.y_cursor], width=dp(1))

    def title_card(self) -> None:
        self.start()
        self.y_cursor = H * 0.68
        self.put(texture(MEDITATION, 110, C.PRIMARY, font="Icons"))
        self.put(texture(t("card.title"), 32, C.TEXT, bold=True, width=W * 0.9), gap=dp(28))
        self.put(texture(t("card.subtitle"), 19, C.TEXT_SECONDARY, width=W * 0.78), gap=dp(22))
        self.rule(dp(34))
        self.put(texture(t("card.platforms"), 16, C.TEXT_MUTED), gap=dp(22))

    def headset_card(self, rows: int) -> None:
        self.start()
        self.y_cursor = H * 0.80
        self.put(texture(t("card.headset"), 28, C.TEXT, bold=True))
        self.y_cursor -= dp(36)
        for i, (icon, key) in enumerate(STEPS[:rows], 1):
            text = texture(f"{i}.  {t(key)}", 19, C.TEXT, width=W * 0.68, align="left")
            glyph = texture(icon, 44, C.PRIMARY, font="Icons")
            row_h = max(text.height, glyph.height)
            top = self.y_cursor - dp(26)
            with self.canvas:
                Color(1, 1, 1, 1)
                Rectangle(texture=glyph, size=glyph.size, pos=(W * 0.08, top - (row_h + glyph.height) / 2))
                Rectangle(texture=text, size=text.size, pos=(W * 0.24, top - (row_h + text.height) / 2))
            self.y_cursor = top - row_h

    def end_card(self) -> None:
        self.start()
        self.y_cursor = H * 0.66
        self.put(texture(DOWNLOAD, 90, C.PRIMARY, font="Icons"))
        self.put(texture(t("card.end_title"), 24, C.TEXT, bold=True, width=W * 0.9), gap=dp(26))
        self.put(texture(t("card.url"), 19, C.PRIMARY, bold=True, width=W * 0.9), gap=dp(20))
        self.put(texture(t("card.free"), 17, C.TEXT_SECONDARY, width=W * 0.9), gap=dp(40))
        self.rule(dp(30))
        self.put(texture(t("card.disclaimer"), 16, C.TEXT_MUTED), gap=dp(22))


class CardsApp(App):
    def build(self):
        self.card = Card()
        Clock.schedule_once(self.render, 1.0)
        return self.card

    def render(self, _dt) -> None:
        out = sys.argv[1]
        jobs = [("title", self.card.title_card)]
        jobs += [(f"headset_{n}", lambda n=n: self.card.headset_card(n)) for n in range(1, len(STEPS) + 1)]
        jobs += [("end", self.card.end_card)]
        for name, draw in jobs:
            draw()
            self.card.export_to_png(os.path.join(out, f"card_{name}.png"))
            log.info(f"card_{name}.png")
        os._exit(0)


if __name__ == "__main__":
    CardsApp().run()
