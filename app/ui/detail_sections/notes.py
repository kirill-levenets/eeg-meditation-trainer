"""The session detail's notes: the notes and mood a user keeps for a session, with its labels between them."""
from collections.abc import Callable

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.ui.hooks import Hook
from app.ui.session_labels import mood_text
from app.ui.theme import C, F, S, ThemedLabel, ThemedTextInput, TouchSlider, fit_height_to_text, fit_width_to_text


def _field_label(text: str) -> ThemedLabel:
    label = ThemedLabel(text=text, font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint_y=None, halign="left",
                        valign="bottom", padding=[0, dp(4)])
    fit_height_to_text(label)
    return label


class MoodSlider(BoxLayout):
    """A session's mood on a slider from 1 to 5, whose ends say what they mean. An unrated one (0) has no knob until a
    touch rates it, wherever it lands: Kivy reports no change for a tap on the value it already holds."""

    def __init__(self, on_change: Callable[[], None]) -> None:
        super().__init__(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self._on_change = on_change
        self._rated = False
        self.slider = TouchSlider(min=1, max=5, value=3, step=1)
        self._knob = tuple(self.slider.cursor_size)
        self.slider.bind(on_touch_down=self._on_slider_touch, value=lambda *_a: self._rate())
        for part in (self._end("1 low"), self.slider, self._end("5 high")):
            self.add_widget(part)

    @staticmethod
    def _end(text: str) -> ThemedLabel:
        label = ThemedLabel(text=text, font_size=F.SMALL, color=C.TEXT_SECONDARY, size_hint_x=None)
        fit_width_to_text(label)
        return label

    @property
    def mood(self) -> int:
        return int(self.slider.value) if self._rated else 0

    def show(self, mood: int) -> None:
        self.slider.value = mood or 3  # an unrated one's first touch may land anywhere
        self._set_rated(bool(mood))

    def _on_slider_touch(self, slider, touch) -> bool:
        if slider.collide_point(*touch.pos):
            self._rate()
        return False

    def _rate(self) -> None:
        self._set_rated(True)

    def _set_rated(self, rated: bool) -> None:
        self._rated = rated
        self.slider.cursor_size = self._knob if rated else (0, 0)
        self._on_change()


class SessionNotes:
    """Builds the fields into `layout`, the session's `labels` (its own widget, which applies a change at once) after
    the notes. Every way out of the detail saves them (`flush`), and only what differs from what was shown or last
    saved, through `on_save`, which returns True once it is saved."""

    on_save = Hook(default=False)  # (**fields: notes, mood) -> saved

    def __init__(self, layout, labels) -> None:
        layout.add_widget(_field_label("Notes:"))
        self.notes_input = ThemedTextInput(hint_text="Enter session notes...", multiline=True, size_hint_y=None,
                                           height=dp(80), font_size=F.BODY, foreground_color=C.TEXT,
                                           background_color=C.BG_INPUT, cursor_color=C.SELECTED)
        layout.add_widget(self.notes_input)
        layout.add_widget(_field_label("Labels:"))
        layout.add_widget(labels)
        mood_label = _field_label("Mood:")
        layout.add_widget(mood_label)
        self.mood = MoodSlider(lambda: setattr(mood_label, "text", f"Mood: {mood_text(self.mood.mood)}"))
        layout.add_widget(self.mood)
        self._saved: dict | None = None  # the fields as shown or last saved

    def show(self, session: dict) -> None:
        self.notes_input.text = session.get("notes", "")
        self.mood.show(session.get("mood_rating") or 0)
        self._saved = self._fields()

    def _fields(self) -> dict:
        return {"notes": self.notes_input.text, "mood": self.mood.mood}

    def flush(self) -> None:
        """Save the fields that changed since they were shown or last saved."""
        saved, shown = self._saved or {}, self._fields()
        changes = {key: now for key, now in shown.items() if saved.get(key) != now}
        if changes and self.on_save(**changes):
            self._saved = shown

    def forget(self) -> None:
        """The session is deleted: what was typed for it has nowhere to go."""
        self._saved = self._fields()
