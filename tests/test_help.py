"""The in-app help: in the device's language, the Ukrainian topics mirroring the English, every character drawable."""
import pathlib
import re

import kivy
import pytest

from app import android_jni
from app.config import METRICS
from app.metrics.mind_state import MindState
from app.ui import help_screen
from app.ui.help_screen import HelpScreen, text_block
from app.ui.help_texts import HELP_DIR, help_language, load_help_topics
from app.ui.hooks import wire
from app.ui.theme import Icons, ThemedLabel
from app.ui.widgets.scroll_jump import rest_at
from tests._app import calls_of, settle
from tests._font_glyphs import font_codepoints

FONTS = pathlib.Path(kivy.__path__[0]) / "data" / "fonts"


@pytest.mark.parametrize("name", ["help_en.txt", "help_ua.txt"])
def test_every_help_character_has_a_glyph_in_roboto(name):
    text = (pathlib.Path(HELP_DIR) / name).read_text(encoding="utf-8")
    for font in ("Roboto-Regular.ttf", "Roboto-Bold.ttf"):  # body, and the topics' titles
        drawable = font_codepoints(FONTS / font)
        missing = sorted({c for c in text if c not in "\n" and ord(c) not in drawable})
        assert not missing, f"{name} draws as empty boxes in {font}: {missing}"


def test_the_ukrainian_help_mirrors_the_english_topic_by_topic():
    en, ua = load_help_topics("en"), load_help_topics("ua")
    assert [topic.key for topic in ua] == [topic.key for topic in en]
    assert len({topic.key for topic in en}) == len(en) == len({topic.name for topic in en})
    for ours, theirs in zip(en, ua, strict=True):
        assert len(theirs.lines) == len(ours.lines), ours.key
        for line, mirrored in zip(ours.lines, theirs.lines, strict=True):
            assert re.findall(r"\d+", mirrored) == re.findall(r"\d+", line), (ours.key, line)  # the same facts, in order


@pytest.mark.parametrize("lang", ["en", "ua"])
def test_the_help_has_no_line_wrapped_by_hand(lang):
    """A line is a whole paragraph or list item, which wraps at the screen's width and text size: one broken by hand goes
    on in the next with a small letter."""
    for topic in load_help_topics(lang):
        broken = [line for line in topic.lines if line[0].islower()]
        assert not broken, (topic.key, broken)


@pytest.mark.parametrize("lang", ["en", "ua"])
def test_the_help_explains_every_mind_state_and_what_sets_it(lang):
    """By the name the Session screen shows, in the order the engine tries them, with the engine's own numbers."""
    [body] = ["\n".join(topic.lines) for topic in load_help_topics(lang) if topic.key == "states"]
    assert re.findall(r"^- ([A-Z][a-z ]+?) —", body, re.M) == list(MindState)
    limits = [METRICS.STABILITY_BUFFER_SECONDS, METRICS.DISTRACTION_LIMIT, METRICS.SINKING_LIMIT]
    assert [int(n) for n in re.findall(r"\d+", body)] == limits


# ---- the screen ----


@pytest.fixture
def screen(phone):
    left = []
    help_ = HelpScreen()
    wire(help_, on_back=lambda: left.append(1))
    help_.left = left
    phone.add_widget(help_)
    return help_


def _titles(help_) -> list[str]:
    return [next(w.text for w in row.walk(restrict=True) if isinstance(w, ThemedLabel) and w.text) for row in help_._rows]


def test_the_help_opens_as_the_list_of_its_topics_in_the_help_language(screen, monkeypatch):
    monkeypatch.setattr(help_screen, "help_language", lambda: "ua")
    screen.open("Settings")
    settle()
    assert _titles(screen) == [topic.name for topic in load_help_topics("ua")]
    assert screen.shown is None and screen._back_button.text == "Settings"


def test_a_topic_opens_on_its_page_and_back_returns_to_the_list_where_it_was(screen, monkeypatch):
    built = calls_of(monkeypatch, help_screen, "text_block")
    screen.open("Settings")
    settle()
    assert not built
    rest_at(screen._scroll, 0.4)
    topic = next(t for t in screen.topics if t.key == "sets")
    screen._rows[screen.topics.index(topic)].dispatch("on_release")
    settle()
    assert tuple(line for line, in built) == topic.lines  # its page alone, not every topic's
    texts = [w.text for w in screen._page.walk() if isinstance(w, ThemedLabel)]
    assert texts[0] == topic.name and screen._scroll.scroll_y == 1
    assert [t for t in texts[1:] if t == topic.lines[0]] and screen._back_button.text == "Help"
    screen.back()
    settle()
    assert screen.shown is None and screen._scroll.scroll_y == pytest.approx(0.4, abs=0.01) and not screen.left
    screen.back()
    assert screen.left == [1]
    screen.open("Settings")
    settle()
    assert screen._scroll.scroll_y == 1  # another opening starts at the top


def test_a_topic_opened_from_a_tip_goes_back_to_where_it_was_opened(screen):
    screen.open("Session", "graphs")
    assert screen.shown == "graphs" and screen._back_button.text == "Session"
    screen.back()
    assert screen.left == [1]
    screen.open("Settings")  # the next opening is the list's
    assert screen.shown is None and screen._scroll.scroll_y == 1


def test_a_list_items_mark_stands_before_its_text():
    row = text_block("10. Tap Start")
    assert [w.text for w in reversed(row.children)] == ["10.", "Tap Start"]
    assert [w.text for w in reversed(text_block("- Rain").children)] == ["•", "Rain"]
    front = row.children[-1]
    front.font_size *= 2  # a text size change while the page shows
    front.texture_update()
    assert list(front.size) == list(front.texture_size) and front.text_size == [None, None]  # still on one line
    for paragraph in ("A 10-minute timer", "Shamatha - the calm"):  # a number or a dash inside the text is no mark
        assert text_block(paragraph).text == paragraph


def test_settings_help_row_opens_the_help_and_back_returns(fresh_app):
    app = fresh_app
    app._nav.switch("settings")
    row = next(w for w in app._settings_screen.walk() if getattr(w, "text", None) == help_screen.TITLE)
    assert [w.text for w in row.children if isinstance(w, ThemedLabel)][0] == Icons.CHEVRON_RIGHT  # it opens a page
    row.dispatch("on_release")
    assert app._sm.current == "help" and app._help_screen.shown is None
    app._help_screen.show_topic("programs")
    app._nav.on_keyboard(None, 27)
    assert app._sm.current == "help" and app._help_screen.shown is None
    app._nav.on_keyboard(None, 27)
    assert app._sm.current == "settings"


@pytest.mark.parametrize("env, lang", [
    ({"LANG": "uk_UA.UTF-8"}, "ua"),
    ({"LANGUAGE": "uk:en", "LANG": "en_US.UTF-8"}, "ua"),  # LANGUAGE's first choice wins
    ({"LANGUAGE": "ru:uk"}, "ua"),  # no Russian help: the next language in the list
    ({"LC_ALL": "de_DE.UTF-8", "LANG": "uk_UA.UTF-8"}, "en"),  # LC_ALL overrides LANG; no German help
    ({"LANG": "C"}, "en"),
    ({}, "en"),
])
def test_the_help_follows_the_desktop_locale(monkeypatch, env, lang):
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    for var, value in env.items():
        monkeypatch.setenv(var, value)
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    assert help_language() == lang


def test_the_help_follows_the_android_locale_and_falls_back_to_english(monkeypatch):
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    monkeypatch.setattr(android_jni, "language", lambda: "uk")
    assert help_language() == "ua"

    def jni_fails():
        raise RuntimeError("no JVM")
    monkeypatch.setattr(android_jni, "language", jni_fails)
    assert help_language() == "en"


def test_a_language_without_a_help_file_reads_the_english_help():
    assert load_help_topics("de") == load_help_topics("en")
