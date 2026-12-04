import unittest

from app.ui.widgets.loading_overlay import LoadingOverlay
from tests._app import KIVY_CLOCK


class TestLoadingOverlay(unittest.TestCase):
    def test_starts_hidden(self):
        ov = LoadingOverlay()
        self.assertEqual(ov.opacity, 0)
        self.assertEqual(tuple(ov.size_hint), (0, 0))
        self.assertFalse(ov.is_visible)

    def test_show_makes_visible_and_sets_text(self):
        ov = LoadingOverlay()
        ov.show("Loading session")
        self.assertEqual(ov.opacity, 1)
        self.assertEqual(tuple(ov.size_hint), (1, 1))
        self.assertEqual(ov._status.text, "Loading session")
        self.assertTrue(ov.is_visible)
        self.assertIsNotNone(ov._dot_event)
        ov.hide()

    def test_update_only_when_visible(self):
        ov = LoadingOverlay()
        ov.update("ignored while hidden")
        self.assertEqual(ov._status.text, "")
        ov.show("first")
        ov.update("second")
        self.assertEqual(ov._status.text, "second")
        ov.hide()

    def test_hide_collapses_and_cancels_animation(self):
        ov = LoadingOverlay()
        ov.show("x")
        ov.hide()
        self.assertEqual(ov.opacity, 0)
        self.assertEqual(tuple(ov.size_hint), (0, 0))
        self.assertIsNone(ov._dot_event)
        self.assertFalse(ov.is_visible)

    def test_hide_before_show_is_safe(self):
        ov = LoadingOverlay()
        ov.hide()  # must not raise
        self.assertIsNone(ov._dot_event)

    def test_blocks_touches_while_visible(self):
        ov = LoadingOverlay()

        class _T:
            pos = (10, 10)
            x = 10
            y = 10

        self.assertFalse(ov.on_touch_down(_T()))  # hidden: passes through
        ov.show("x")
        self.assertTrue(ov.on_touch_down(_T()))  # visible: swallowed
        ov.hide()

    def test_a_delayed_show_is_modal_at_once_and_paints_after_the_delay(self):
        ov = LoadingOverlay()
        with KIVY_CLOCK.held():
            ov.show("Deleting", delay=0.15)
            self.assertTrue(ov.on_touch_down(_Touch()))  # the screen behind takes no taps at once
            KIVY_CLOCK.advance(0.1)
            self.assertFalse(ov.is_visible)  # a job that ends sooner never flashes it
            KIVY_CLOCK.advance(0.05)
            self.assertTrue(ov.is_visible)
        self.assertEqual(ov._status.text, "Deleting")
        ov.hide()

    def test_hide_before_the_delay_never_paints_and_releases_touches(self):
        ov = LoadingOverlay()
        with KIVY_CLOCK.held():
            ov.show("x", delay=0.15)
            ov.hide()
            KIVY_CLOCK.advance(0.15)
        self.assertFalse(ov.is_visible)
        self.assertFalse(ov.on_touch_down(_Touch()))


class _Touch:
    pos = (10, 10)
    x = 10
    y = 10


