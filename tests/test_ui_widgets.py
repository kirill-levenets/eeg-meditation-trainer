import unittest
from unittest import mock

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.widget import Widget

import app.ui.settings_sections.common as common
import app.ui.settings_sections.device as device_section
from app.ui.detail_sections.graphs import detail_graph_data
from app.ui.graph_kinds import GraphKind
from app.ui.graph_scroll import GraphAwareScrollView
from app.ui.headset import filter_mindwave
from app.ui.hooks import wire
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.settings_sections.device import DeviceSection
from app.ui.settings_sections.formulas import FormulaSection
from app.ui.settings_sections.timer import TimerSound
from app.ui.theme import S
from app.ui.widgets.accordion import ThemedAccordion
from tests._graph import bare
from tests._settings_section import settings_section


class _FakeTouch:
    """Minimal touch stand-in for on_touch_down hit-testing.

    sx/sy are normalized window coords; for a parentless widget at the window
    origin, window space == widget space, so they mirror x/y.
    """

    def __init__(self, x, y, button=None):
        from kivy.core.window import Window
        self.pos = (x, y)
        self.x = x
        self.y = y
        self.sx = x / Window.width
        self.sy = y / Window.height
        self.uid = id(self)
        self.ud = {}
        self.grabbed = False
        self.grab_current = None
        if button is not None:
            self.button = button

    def grab(self, w):
        self.grabbed = True

    def ungrab(self, w):
        self.grabbed = False

    # no-ops so a touch can pass through ScrollView's transform machinery
    def push(self, *a):
        pass

    def pop(self, *a):
        pass

    def apply_transform_2d(self, *a):
        pass


class TestGraphExpandAffordance(unittest.TestCase):
    """Expand-to-fullscreen affordance on the shared graph widget."""

    def _make_graph(self):
        g = ScrollableGraphWidget(GraphKind(colors={"a": (1, 0, 0, 1)}, scales={"a": 100.0}, viewport_seconds=10))
        g.pos = (0, 0)
        g.size = (400, 300)
        return g

    def test_no_icon_without_callback(self):
        g = self._make_graph()
        self.assertIsNone(g._expand_icon_rect())

    def test_icon_rect_present_with_callback(self):
        g = self._make_graph()
        g.set_expand_callback(lambda src: None)
        rect = g._expand_icon_rect()
        self.assertIsNotNone(rect)
        x, y, w, h = rect
        # top-right, inside widget bounds
        self.assertGreater(x, g.x + g.width / 2)
        self.assertGreater(y, g.y + g.height / 2)
        self.assertLessEqual(x + w, g.x + g.width)
        self.assertLessEqual(y + h, g.y + g.height)

    def test_icon_hidden_when_too_small(self):
        g = self._make_graph()
        g.set_expand_callback(lambda src: None)
        g.size = (30, 30)
        self.assertIsNone(g._expand_icon_rect())

    def test_point_in_rect(self):
        from app.ui.touch_utils import point_in_rect
        self.assertFalse(point_in_rect(0, 0, None))
        self.assertTrue(point_in_rect(5, 5, (0, 0, 10, 10)))
        self.assertFalse(point_in_rect(20, 5, (0, 0, 10, 10)))

    def test_a_tap_on_the_icon_fires_its_callback_on_release(self):
        # The icon sits over the data: a gesture that starts on it must still pan, so it fires on a clean tap's release.
        g = self._make_graph()
        fired = []
        g.set_expand_callback(lambda src: fired.append(src))
        x, y, w, h = g._expand_icon_rect()
        touch = _FakeTouch(x + w / 2, y + h / 2)
        self.assertTrue(g.on_touch_down(touch))
        self.assertEqual(fired, [])
        touch.grab_current = g
        g.on_touch_up(touch)
        self.assertEqual(fired, [g])

    def test_tap_off_icon_does_not_fire_callback(self):
        g = self._make_graph()
        fired = []
        g.set_expand_callback(lambda src: fired.append(src))
        touch = _FakeTouch(g.x + 20, g.y + 20)  # bottom-left, away from icon
        g.on_touch_down(touch)
        self.assertEqual(fired, [])
        self.assertTrue(touch.grabbed)  # normal grab path

    def test_no_callback_normal_grab(self):
        g = self._make_graph()
        touch = _FakeTouch(g.x + g.width / 2, g.y + g.height / 2)
        result = g.on_touch_down(touch)
        self.assertTrue(result)
        self.assertTrue(touch.grabbed)


class TestGraphAwareScrollViewGuard(unittest.TestCase):
    """A graph whose logical bounds overflow the viewport must not steal touches
    aimed at widgets sitting outside the ScrollView (e.g. the Metrics/Raw toggle)."""

    def _make(self, viewport_h):
        sv = GraphAwareScrollView()
        sv.pos = (0, 0)
        sv.size = (400, viewport_h)
        g = ScrollableGraphWidget(GraphKind(colors={"a": (1, 0, 0, 1)}, scales={"a": 100.0}))
        g.pos = (0, 0)
        g.size = (400, 600)  # graph logical bounds always 600 tall
        sv.add_widget(g)
        return sv, g

    def test_touch_above_viewport_not_stolen(self):
        sv, g = self._make(viewport_h=200)
        touch = _FakeTouch(200, 300)  # outside viewport (y>200) but inside graph (y<600)
        self.assertIsNone(sv._graph_under_touch(touch))  # the graph's bounds cover it, but it isn't drawn there
        sv.on_touch_down(touch)
        self.assertEqual(len(g._grabbed_touches), 0)  # ...but the guard stops the graph grabbing it

    def test_touch_inside_viewport_reaches_graph(self):
        sv, g = self._make(viewport_h=600)
        touch = _FakeTouch(200, 300)  # inside both
        sv.on_touch_down(touch)
        self.assertEqual(len(g._grabbed_touches), 1)  # graph received and grabbed it


class TestScrollableGraphWidget(unittest.TestCase):
    """Test ScrollableGraphWidget data management (no rendering)."""

    def setUp(self):
        self.graph = ScrollableGraphWidget(GraphKind(colors={"a": (1, 0, 0, 1), "b": (0, 1, 0, 1)},
                                                     scales={"a": 100.0, "b": 200.0}, viewport_seconds=10))

    def test_initial_state(self):
        self.assertEqual(self.graph.total_points, 0)
        self.assertEqual(self.graph.max_scroll, 0)

    def test_add_points(self):
        for i in range(5):
            self.graph.add_point({"a": float(i), "b": float(i * 2)})
        self.assertEqual(self.graph.total_points, 5)

    def test_max_scroll_with_enough_data(self):
        vp = self.graph.viewport_points
        for _i in range(vp + 10):
            self.graph.add_point({"a": 1.0, "b": 2.0})
        self.assertEqual(self.graph.max_scroll, 10)

    def test_set_scroll_offset_clamped(self):
        self.graph.set_scroll_offset(999)
        self.assertEqual(self.graph._scroll_offset, 0)

    def test_clear_data(self):
        for _i in range(5):
            self.graph.add_point({"a": 1.0, "b": 2.0})
        self.graph.clear_data()
        self.assertEqual(self.graph.total_points, 0)

    def test_set_visible(self):
        self.graph.set_visible("a", False)
        self.assertFalse(self.graph._visible["a"])
        self.graph.set_visible("a", True)
        self.assertTrue(self.graph._visible["a"])

    def test_load_static_data(self):
        series = {"a": [1.0, 2.0, 3.0, 4.0], "b": [10.0, 20.0, 30.0, 40.0]}
        self.graph.load_static_data(series)
        self.assertEqual(self.graph.total_points, 4)
        self.assertEqual(self.graph._scroll_offset, 0)

    def test_show_flags_default_true(self):
        self.assertTrue(self.graph._show_value_labels)
        self.assertTrue(self.graph._show_timestamps)

    def test_show_flags_disabled(self):
        g = bare(ScrollableGraphWidget(GraphKind(colors={"x": (1, 0, 0, 1)}, scales={"x": 100.0})))
        self.assertFalse(g._show_value_labels)
        self.assertFalse(g._show_timestamps)


class TestGraphTouchScroll(unittest.TestCase):
    """Test horizontal touch-drag scrolling on graph widgets."""

    def setUp(self):
        self.graph = ScrollableGraphWidget(GraphKind(colors={"a": (1, 0, 0, 1)}, scales={"a": 100.0},
                                                     viewport_seconds=10))

    def test_touch_fields_initialized(self):
        self.assertEqual(self.graph._grabbed_touches, {})
        self.assertEqual(self.graph._touch_start_offset, 0)

    def test_touch_down_outside_ignored(self):
        from unittest.mock import MagicMock
        touch = MagicMock()
        touch.pos = (-100, -100)
        result = self.graph.on_touch_down(touch)
        self.assertFalse(result)


class TestGraphBipolarAndBatch(unittest.TestCase):
    """Test bipolar mode and batch point adding."""

    def test_bipolar_flag_stored(self):
        g = ScrollableGraphWidget(GraphKind(colors={"eeg": (1, 1, 1, 1)}, scales={"eeg": 100.0}, bipolar=True))
        self.assertTrue(g._bipolar)

    def test_custom_sample_rate_and_max_points(self):
        g = ScrollableGraphWidget(GraphKind(colors={"eeg": (1, 1, 1, 1)}, scales={"eeg": 100.0}, sample_rate=128.0,
                                            viewport_seconds=10),
                                  max_points=7680)
        self.assertEqual(g._sample_rate, 128.0)
        self.assertEqual(g._viewport_points, 1280)
        self.assertEqual(g._data["eeg"].maxlen, 7680)

    def test_add_points_batch(self):
        g = ScrollableGraphWidget(GraphKind(colors={"eeg": (1, 1, 1, 1)}, scales={"eeg": 100.0}), max_points=1000)
        g.add_points_batch("eeg", [1.0, 2.0, -3.0, 4.0])
        self.assertEqual(g._total_points, 4)
        self.assertEqual(list(g._data["eeg"]), [1.0, 2.0, -3.0, 4.0])

    def test_set_threshold(self):
        g = ScrollableGraphWidget(GraphKind(colors={"med": (1, 1, 1, 1)}, scales={"med": 200.0}))
        g.set_threshold(100.0)
        self.assertEqual(g._threshold_value, 100.0)

    def test_set_threshold_none_clears(self):
        g = ScrollableGraphWidget(GraphKind(colors={"med": (1, 1, 1, 1)}, scales={"med": 200.0}))
        g.set_threshold(100.0)
        g.set_threshold(None)
        self.assertIsNone(g._threshold_value)


class TestDiaryScreenUI(unittest.TestCase):
    """Test diary screen UI components."""

    def test_diary_preview_loads_all_graphs(self):
        from app.ui.diary_screen import DiaryScreen
        screen = DiaryScreen()
        rows = [
            {"meditation_score": 50 + i, "shamatha_score": 30 + i,
             "distraction": 20, "sinking": 10,
             "delta_raw": 300, "theta_raw": 200,
             "alpha1_raw": 400, "alpha2_raw": 350,
             "beta1_raw": 100, "beta2_raw": 80,
             "gamma1_raw": 30, "gamma2_raw": 20}
            for i in range(10)
        ]
        data = detail_graph_data(rows, {})
        for section in screen.graphs.fill_order():
            screen.graphs.fill(section, data)
        self.assertEqual(screen.graphs.metrics.total_points, 10)
        self.assertEqual(screen.graphs.raw.total_points, 10 * 256)
        self.assertEqual(screen.graphs.freq.total_points, 10)

    def test_diary_tab_switching(self):
        from app.ui.diary_screen import DiaryScreen
        screen = DiaryScreen()
        self.assertEqual(screen.graphs.tab, "metrics")
        screen.graphs.show_tab("raw")
        self.assertEqual(screen.graphs.tab, "raw")
        screen.graphs.show_tab("freq")
        self.assertEqual(screen.graphs.tab, "freq")
        screen.graphs.show_tab("metrics")
        self.assertEqual(screen.graphs.tab, "metrics")

    def test_set_metrics_threshold(self):
        from app.ui.diary_screen import DiaryScreen
        screen = DiaryScreen()
        screen.graphs.set_threshold(80.0)
        self.assertEqual(screen.graphs.metrics._threshold_value, 80.0)



class TestCenteredTextInput(unittest.TestCase):
    """Text is centered horizontally (halign) and vertically (symmetric padding)."""

    def test_centered_alignment(self):
        from app.ui.theme import CenteredTextInput
        ti = CenteredTextInput(size_hint=(None, None), size=(120, 40))
        ti._recenter()
        self.assertEqual(ti.halign, "center")          # horizontal
        pad = ti.padding
        self.assertEqual(pad[1], pad[3])               # vertical: top == bottom
        self.assertGreaterEqual(pad[1], 0)


class TestLegendBarActiveMarker(unittest.TestCase):
    """The 'training now' series is bolded with a marker; others are plain."""

    def test_active_item_is_bold_and_marked(self):
        from app.ui.widgets.legend import LegendBar
        bar = LegendBar()
        bar.set_items(
            [("Shamatha", (1, 1, 1, 1)), ("NS Meditation", (0, 1, 0, 1))],
            active_text="NS Meditation",
        )
        labels = {c.text: c.bold for c in bar.children}
        self.assertIn("» NS Meditation", labels)
        self.assertTrue(labels["» NS Meditation"])      # active is bold
        self.assertIn("Shamatha", labels)
        self.assertFalse(labels["Shamatha"])            # inactive is plain
        # No active_text -> nothing marked.
        bar.set_items([("Shamatha", (1, 1, 1, 1))])
        self.assertEqual([c.text for c in bar.children], ["Shamatha"])


class TestScrollableGraphSetSeriesName(unittest.TestCase):
    """set_series_name updates the label and fires the visibility callback."""

    def test_set_series_name_updates_label_and_fires_callback(self):
        fired = []
        g = ScrollableGraphWidget(GraphKind(colors={"custom_formula": (1, 0, 0, 1)}, scales={"custom_formula": 200.0}))
        wire(g, on_series_change=lambda: fired.append(True))
        g.set_series_name("custom_formula", "Alpha Ratio")
        self.assertEqual(g.series_name("custom_formula"), "Alpha Ratio")
        self.assertTrue(fired)


class TestSettingsTimerSoundRow(unittest.TestCase):
    """The timer end sound is picked the way the feedback sounds are: one button, Default bell or Custom file...; a
    loaded path shows on it without counting as a change, and a pick reaches TimerState through the change callback."""

    def setUp(self):
        self.sound = settings_section(lambda section, _scroll: TimerSound(section))
        self.captured = []
        wire(self.sound, on_change=self.captured.append)

    def _tap(self, label):
        """Open the button's picker and tap `label` in it."""
        offered = []
        with mock.patch.object(common, "make_scroll_popup", lambda title, rows, **_k: offered.extend(rows) or mock.Mock()):
            self.sound.button.dispatch("on_release")
        next(b for b in offered if b.text == label).dispatch("on_release")
        return offered

    def test_a_loaded_path_shows_on_the_button_without_a_change(self):
        self.sound.show("/tmp/bell.wav")
        self.assertEqual(self.sound.path, "/tmp/bell.wav")
        self.assertEqual(self.sound.button.text, "Custom: bell.wav")
        self.assertEqual(self.captured, [])

    def test_default_bell_clears_the_custom_file(self):
        self.sound.show("/tmp/bell.wav")
        self._tap("Default bell")
        self.assertEqual(self.sound.path, "")
        self.assertEqual(self.sound.button.text, "Default bell")
        self.assertEqual(self.captured, [""])

    def test_custom_file_takes_the_picked_file(self):
        with mock.patch.object(common, "open_audio_file_chooser", lambda on_select, **_k: on_select("/tmp/gong.mp3")):
            self._tap("Custom file...")
        self.assertEqual(self.sound.path, "/tmp/gong.mp3")
        self.assertEqual(self.sound.button.text, "Custom: gong.mp3")
        self.assertEqual(self.captured, ["/tmp/gong.mp3"])

    def test_the_button_offers_default_bell_and_a_custom_file(self):
        self.assertEqual([b.text for b in self._tap("Default bell")], ["Default bell", "Custom file..."])

    def test_test_button_invokes_callback(self):
        called = []
        wire(self.sound, on_test=lambda: called.append(True))
        self.sound.test_button.dispatch("on_release")
        self.assertEqual(called, [True])

    def test_test_button_toggles_to_stop_then_back(self):
        # Long custom files would otherwise keep playing with no UI control
        # to interrupt them. The Test button doubles as a Stop button.
        played = []
        stopped = []
        wire(self.sound, on_test=lambda: played.append(True), on_stop=lambda: stopped.append(True))

        self.assertEqual(self.sound.test_button.text, "Test")
        self.sound.test_button.dispatch("on_release")
        self.assertEqual(self.sound.test_button.text, "Stop")
        self.assertEqual(played, [True])
        self.assertEqual(stopped, [])

        # Second tap stops playback and reverts text.
        self.sound.test_button.dispatch("on_release")
        self.assertEqual(self.sound.test_button.text, "Test")
        self.assertEqual(stopped, [True])
        self.assertEqual(played, [True])  # unchanged

    def test_natural_playback_end_resets_button_text(self):
        stopped = []
        wire(self.sound, on_test=lambda: None, on_stop=lambda: stopped.append(True))
        self.sound.test_button.dispatch("on_release")
        self.assertEqual(self.sound.test_button.text, "Stop")
        # The engine's end-of-sound callback.
        self.sound.test_ended()
        self.assertEqual(self.sound.test_button.text, "Test")
        self.sound.test_button.dispatch("on_release")  # a tap after the end plays it again, not stop
        self.assertEqual((self.sound.test_button.text, stopped), ("Stop", []))


class TestSettingsFormulaSlots(unittest.TestCase):
    """Settings exposes three named formula slots, each with its own name input, formula input, and status label; each
    slot's Apply and Save report that slot."""

    def setUp(self):
        self.formulas = settings_section(lambda section, _scroll: FormulaSection(section))

    def _type(self, idx, name, formula):
        slot = self.formulas.slots[idx]
        slot._name_input.text, slot._formula_input.text = name, formula
        return slot

    def _button(self, idx, text):
        slot = self.formulas.slots[idx]
        section = slot._name_input.parent
        rows = section.children[::-1]
        buttons = rows[rows.index(slot._formula_input) + 1]
        return next(b for b in buttons.children if b.text == text)

    def test_settings_has_three_formula_slots(self):
        self.assertEqual(len(self.formulas.slots), 3)
        names = [w.hint_text for w in self.formulas.slots[0]._name_input.parent.children[::-1]
                 if getattr(w, "hint_text", "").startswith("name")]
        self.assertEqual(names, [f"name (default Custom {i})" for i in (1, 2, 3)])

    def test_apply_reports_its_slot_with_the_name_and_formula_trimmed(self):
        captured = []
        wire(self.formulas, on_formula_slot_change=lambda idx, name, formula: captured.append((idx, name, formula)))
        self._type(1, "  Focus  ", "  alpha + beta  ")
        self._button(1, "Apply").dispatch("on_release")
        self.formulas.slots[1]._formula_input.dispatch("on_text_validate")  # Enter applies too
        self.assertEqual(captured, [(1, "Focus", "alpha + beta")] * 2)

    def test_save_reports_its_slot_with_the_name_and_formula(self):
        captured = []
        wire(self.formulas, on_save_formula=lambda idx, name, formula: captured.append((idx, name, formula)))
        self._type(2, "Calm", "theta / (delta + 1)")
        self._button(2, "Save").dispatch("on_release")
        self.assertEqual(captured, [(2, "Calm", "theta / (delta + 1)")])

    def test_show_reflects_into_the_slot_s_inputs(self):
        self.formulas.slots[0].show("MyName", "alpha")
        self.assertEqual((self.formulas.slots[0].name, self.formulas.slots[0].formula), ("MyName", "alpha"))
        self.assertEqual((self.formulas.slots[1].name, self.formulas.slots[1].formula), ("", ""))

    def test_a_status_shows_under_its_own_slot(self):
        from app.ui.theme import C
        self.formulas.slots[1].show_status("boom", is_error=True)
        self.assertEqual(self.formulas.slots[1]._status.text, "boom")
        self.assertEqual(tuple(self.formulas.slots[1]._status.color), tuple(C.DANGER))
        self.assertEqual(self.formulas.slots[0]._status.text, "")  # slot 0 untouched
        self.formulas.slots[1].show_status("ok")
        self.assertEqual(tuple(self.formulas.slots[1]._status.color), tuple(C.ACCENT))


class TestAccordionSection(unittest.TestCase):
    """A fold is its header over all its content, laid out at full height in the page's scroll view; folded, its
    content is detached."""

    @staticmethod
    def _laid_out(section, *heights):
        """The section's height once rows of these heights are added and laid out (a layout follows on the clock)."""
        for height in heights:
            section.add_widget(Widget(size_hint_y=None, height=height))
        for _ in range(3):
            Clock.tick()
        return section.height

    def test_an_open_section_takes_the_height_of_its_header_and_all_its_content(self):
        # Rows added after it opened (populate_bt_devices in an open Device section), taller than any screen.
        section = ThemedAccordion().add_section("Device", collapsed=False)
        empty = self._laid_out(section)
        self.assertEqual(empty, section._header.height + 2 * S.GAP)  # the content's padding above and below
        self.assertEqual(self._laid_out(section, dp(40)), empty + dp(40))
        self.assertEqual(self._laid_out(section, dp(900)), empty + dp(40) + S.GAP + dp(900))

    def test_a_folded_section_is_its_header_whatever_its_content(self):
        section = ThemedAccordion().add_section("Device", collapsed=True)
        self.assertEqual(self._laid_out(section, dp(220)), section._header.height)

    def test_open_method_expands_section(self):
        acc = ThemedAccordion()
        s1 = acc.add_section("A", collapsed=False)
        s2 = acc.add_section("B", collapsed=True)
        # Opening B must collapse A (only one section open at a time).
        s2.open()
        self.assertFalse(s2._collapsed)
        self.assertTrue(s1._collapsed)

    def test_collapsed_section_detaches_content_from_touch_layer(self):
        # Folded, its content is out of the tree, not hidden: a hidden row would take the taps aimed at the headers
        # beneath it (the folded User Profile picker took the Threshold header's).
        acc = ThemedAccordion()
        section = acc.add_section("A", collapsed=False)
        section.add_widget(Widget())
        self.assertIs(section._content.parent, section)
        section._set_collapsed(True)
        self.assertIsNone(section._content.parent)
        self.assertEqual(section.children, [section._header])
        section._set_collapsed(False)
        self.assertIs(section._content.parent, section)
        self.assertEqual(section.children, [section._content, section._header])  # under its header

    def test_section_collapsed_at_construction_detaches_content(self):
        acc = ThemedAccordion()
        section = acc.add_section("A", collapsed=True)
        self.assertIsNone(section._content.parent)


class TestSettingsDevicePicker(unittest.TestCase):
    """Multi-device routing surface in Settings' Device section."""

    def setUp(self):
        self.device = settings_section(lambda section, scroll: DeviceSection(section, scroll=scroll))

    def test_focus_device_section_shows_banner_and_opens_section(self):
        # Device section starts collapsed. focus_device_section should open it
        # and set the banner text + non-zero height.
        self.assertTrue(self.device._device_section._collapsed)
        self.device.focus_device_section("Pick one of 3 devices")
        Clock.tick()  # the banner takes its text's height once its text is laid out
        self.assertFalse(self.device._device_section._collapsed)
        self.assertEqual(
            self.device._device_picker_banner.text, "Pick one of 3 devices",
        )
        self.assertGreater(self.device._device_picker_banner.height, 0)

    def test_update_device_status_connected_clears_banner(self):
        self.device.focus_device_section("Pick one")
        Clock.tick()
        self.assertGreater(self.device._device_picker_banner.height, 0)
        # Once a device is connected, the prompt must disappear.
        self.device.update_device_status(True, name="MindWave A")
        Clock.tick()
        self.assertEqual(self.device._device_picker_banner.text, "")
        self.assertEqual(self.device._device_picker_banner.height, 0)

    def test_a_failed_scroll_to_the_section_is_logged_not_swallowed(self):
        with mock.patch.object(device_section.logger, "warning") as warning, \
                mock.patch.object(self.device._scroll, "scroll_to", side_effect=ValueError("not in its scroll view")):
            self.device.focus_device_section("Pick one")
            Clock.tick()
        warning.assert_called_once()
        self.assertEqual(self.device._device_picker_banner.text, "Pick one")


class TestFilterMindwave(unittest.TestCase):
    """Which paired devices a scan takes for MindWaves."""

    def test_filter_mindwave_picks_only_matching_names(self):
        devices = [
            {"name": "Bose QC35", "address": "AA:00"},
            {"name": "MindWave Mobile 2", "address": "AA:01"},
            {"name": "neurosky_42", "address": "AA:02"},
            {"name": "Apple Watch", "address": "AA:03"},
            {"name": "MINDWAVE", "address": "AA:04"},
        ]
        out = filter_mindwave(devices)
        self.assertEqual([d["address"] for d in out], ["AA:01", "AA:02", "AA:04"])

    def test_filter_mindwave_handles_missing_name(self):
        out = filter_mindwave([
            {"address": "AA:01"},                  # no 'name' key
            {"name": None, "address": "AA:02"},    # None name
            {"name": "", "address": "AA:03"},      # empty name
        ])
        self.assertEqual(out, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestStyledButtonThemeText(unittest.TestCase):
    """Default (no text_color) StyledButton must follow the live theme text colour,
    not the frozen import-time snapshot (regression: white icons invisible on light themes)."""

    def setUp(self):
        from app.ui.theme import C
        self._C = C
        self._orig = C.current_theme if hasattr(C, "current_theme") else "Dark Blue"

    def tearDown(self):
        self._C.set_theme(self._orig if isinstance(self._orig, str) else "Dark Blue")

    def test_default_glyph_auto_contrasts_with_bg(self):
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        C.set_theme("Dark Blue")
        on_light = StyledButton(text="X", bg_color=[0.95, 0.95, 0.95, 1])  # no text_color -> AUTO
        self.assertLess(on_light.text_color[0], 0.5)            # dark glyph on a light fill
        on_dark = StyledButton(text="Y", bg_color=[0.10, 0.10, 0.12, 1])
        self.assertGreater(on_dark.text_color[0], 0.5)          # light glyph on a dark fill
        # changing the bg re-resolves the glyph
        on_light.bg_color = [0.08, 0.08, 0.10, 1]
        self.assertGreater(on_light.text_color[0], 0.5)

    def test_explicit_text_color_preserved(self):
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        C.set_theme("Light Cream")
        b = StyledButton(text="Y", text_color=[0.9, 0.1, 0.1, 1])
        C.set_theme("Dark Blue")
        self.assertEqual(list(b.text_color), [0.9, 0.1, 0.1, 1])  # explicit colour untouched

    def test_explicit_theme_role_tracks(self):
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        from tests._app import on_window
        C.set_theme("Dark Blue")
        b = StyledButton(text="Z", text_color=C.TEXT)            # explicit theme role
        sec = StyledButton(text="S", text_color=C.TEXT_SECONDARY)
        with on_window(b, sec):
            self.assertGreater(b.text_color[0], 0.5)             # light on dark
            C.set_theme("Light Cream")
            self.assertLess(b.text_color[0], 0.5)                # tracks -> dark on light
            sec_light = list(sec.text_color)
            C.set_theme("Dark Blue")
            self.assertNotEqual(list(sec.text_color), sec_light)  # secondary role tracks too

    def test_disabled_dims_but_stays_legible(self):
        # Kivy's Label draws `disabled_color` (default white@.3 -> invisible on light cards),
        # NOT `color`, while disabled — so assert the property that actually renders.
        from app.ui.theme import C, Icons, _contrast
        from app.ui.widgets.styled_button import StyledButton
        for theme in ("Dark Blue", "Light Green"):
            C.set_theme(theme)
            b = StyledButton(text="Stop", icon=Icons.STOP, bg_color=list(C.BG_CARD), disabled=True)
            bg = b._get_bg()
            self.assertNotEqual(list(b._label.disabled_color), [1, 1, 1, 0.3])     # not the Kivy default
            self.assertNotEqual(list(b._label.disabled_color), list(bg))           # not washed into the bg
            self.assertGreaterEqual(_contrast(b._label.disabled_color, bg), 3.0)   # legible while dimmed
            if b._icon_label is not None:
                self.assertEqual(list(b._icon_label.disabled_color), list(b._label.disabled_color))
            b.disabled = False
            self.assertEqual(list(b._label.color), list(b.text_color))   # restored on enable

    def test_a_disabled_buttons_glyphs_stay_dimmed_when_its_text_colour_changes(self):
        # A new text colour with the same fill (a preset re-selected) repaints no fill: the glyphs must not go live.
        from app.ui.theme import C, Icons, dimmed_fg
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", icon=Icons.CHECK, bg_color=C.BG_CARD, text_color=C.TEXT_MUTED, disabled=True)
        b.text_color = C.ACCENT
        dimmed = dimmed_fg(b._get_bg())
        for label in (b._label, b._icon_label):
            self.assertEqual(list(label.color), dimmed)
            self.assertEqual(list(label.disabled_color), dimmed)
        b.disabled = False
        self.assertEqual(list(b._label.color), list(b.text_color))
        b.text_color = C.TEXT  # enabled, the glyphs take a new colour at once
        self.assertEqual(list(b._label.color), list(b.text_color))
        self.assertEqual(list(b._icon_label.color), list(b.text_color))


class TestStyledButtonIcon(unittest.TestCase):
    """An icon shows beside the text, or alone on a button with no text."""

    def test_the_icon_is_beside_or_instead_of_the_text(self):
        from kivy.metrics import dp

        from app.ui.theme import ICONS_AVAILABLE, Icons
        from app.ui.widgets.styled_button import StyledButton
        if not ICONS_AVAILABLE:
            self.skipTest("no icon font")
        beside = StyledButton(text="Save", icon=Icons.CHECK)
        alone = StyledButton(text="", icon=Icons.PENCIL)
        self.assertEqual(beside.children[::-1], [beside._icon_label, beside._label])
        self.assertEqual((beside._icon_label.size_hint_x, beside._icon_label.width), (None, dp(26)))
        self.assertEqual(alone.children, [alone._icon_label])
        self.assertEqual([b._icon_label.text for b in (beside, alone)], [Icons.CHECK, Icons.PENCIL])

    def test_the_icon_and_the_text_stay_together_in_the_middle_of_a_wide_button(self):
        from kivy.metrics import dp

        from app.ui.theme import ICONS_AVAILABLE, Icons, text_width
        from app.ui.widgets.styled_button import StyledButton
        if not ICONS_AVAILABLE:
            self.skipTest("no icon font")
        button = StyledButton(text="Start", icon=Icons.PLAY, size_hint=(None, None), width=dp(400))
        for text in ("Start", "Resume"):  # a new text is centred again
            button.text = text
            button.do_layout()
            word = text_width(text, button.font_size, True)
            word_left = button._label.center_x - word / 2
            self.assertLess(word_left - button._icon_label.right, dp(8))
            self.assertAlmostEqual(button._icon_label.x - button.x, button.right - (word_left + word), delta=dp(4))

    def test_a_text_that_cannot_be_measured_or_is_not_there_widens_no_side(self):
        """A markup's tags are not its letters, and an icon alone has no text to stand beside."""
        from kivy.metrics import dp

        from app.ui.theme import ICONS_AVAILABLE, Icons, S
        from app.ui.widgets.styled_button import StyledButton
        if not ICONS_AVAILABLE:
            self.skipTest("no icon font")
        marked = StyledButton(text="Save", icon=Icons.CHECK, size_hint=(None, None), width=dp(400))
        marked._label.markup = True
        marked.text = "[b]Save[/b]"
        alone = StyledButton(icon=Icons.PENCIL, size_hint=(None, None), width=dp(400))
        self.assertEqual([marked.padding[0], alone.padding[0]], [S.BTN_PAD, S.BTN_PAD])

    def test_a_rows_icon_stays_at_its_left_side(self):
        """A fold's heading across the screen, whose arrows make one column down the page, and a left-aligned row."""
        from kivy.metrics import dp

        from app.ui.theme import ICONS_AVAILABLE, Icons, S
        from app.ui.widgets.styled_button import StyledButton
        if not ICONS_AVAILABLE:
            self.skipTest("no icon font")
        for kind in ({"fills_box": True}, {"halign": "left"}):
            for text in ("Audio", "Help & Troubleshooting"):
                row = StyledButton(text=text, icon=Icons.CHEVRON_RIGHT, size_hint=(None, None), width=dp(400), **kind)
                row.do_layout()
                self.assertEqual(row._icon_label.x - row.x, S.BTN_PAD, (kind, text))


class TestStyledButtonPressRing(unittest.TestCase):
    """Issue #33 Layer 1 (B): press shows an edge-visible ring that contrasts with the
    SURROUNDING surface (light on dark themes, dark on light) — not the button fill."""

    def setUp(self):
        from app.ui.theme import C
        self._C = C
        self._orig = C.theme_name

    def tearDown(self):
        self._C.set_theme(self._orig)

    def test_press_raises_ring(self):
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        C.set_theme("Dark Blue")
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        self.assertEqual(b._ring_alpha, 0.0)          # idle: no ring
        b.state = "down"
        self.assertEqual(b._ring_alpha, StyledButton._RING_MAX)   # pressed: ring on, immediately

    def test_ring_color_contrasts_surface_not_fill(self):
        # A bright accent fill would give a DARK readable_fg; the ring must instead be light
        # on dark themes so its glow is visible against the card/app bg it's drawn onto.
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        C.set_theme("Dark Blue")
        b = StyledButton(text="Save", bg_color=C.ACCENT)   # bright fill
        self.assertGreater(b._ring_rgb()[0], 0.5)          # light ring on a dark theme
        C.set_theme("Light Cream")
        self.assertLess(b._ring_rgb()[0], 0.5)             # dark ring on a light theme

    def test_ring_resets_when_disabled_while_pressed(self):
        # Disabling a pressed button before release must clear the ring, else re-enabling
        # later repaints a stuck full-opacity ring (no release event ever follows).
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        C.set_theme("Dark Blue")
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        b.state = "down"
        self.assertEqual(b._ring_alpha, StyledButton._RING_MAX)
        b.disabled = True
        self.assertEqual(b._ring_alpha, 0.0)


class TestStyledButtonFlashConfirm(unittest.TestCase):
    """Issue #33 Layer 2 (E): flash_confirm briefly morphs the label/icon to a success
    cue, then reverts to the true original (reentrancy-safe)."""

    def test_swaps_label_then_reverts(self):
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        b.flash_confirm("Saved")
        self.assertTrue(b._confirming)
        self.assertEqual(b._label.text, "Saved")
        b._end_confirm()
        self.assertFalse(b._confirming)
        self.assertEqual(b._label.text, "Save")

    def test_reentrant_keeps_true_original(self):
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        b.flash_confirm("Saved")
        b.flash_confirm("Saved")            # tapped again mid-flash
        self.assertEqual(b._confirm_orig[0], "Save")   # not the intermediate "Saved"
        b._end_confirm()
        self.assertEqual(b._label.text, "Save")

    def test_morphs_and_restores_icon(self):
        from app.ui.theme import C, Icons
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", icon=Icons.PENCIL, bg_color=C.ACCENT)
        b.flash_confirm("Saved", icon=Icons.CHECK)
        self.assertEqual(b._icon_label.text, Icons.CHECK)
        b._end_confirm()
        self.assertEqual(b._icon_label.text, Icons.PENCIL)

    def test_text_only_button_renders_icon_inline(self):
        # No _icon_label to morph, so the glyph is drawn inline via Icons-font markup
        # (a bare MDI codepoint would be tofu in the label's Roboto font).
        from app.ui.theme import C, Icons
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        self.assertIsNone(b._icon_label)
        b.flash_confirm("Saved", icon=Icons.CHECK)
        self.assertTrue(b._label.markup)
        self.assertIn(Icons.CHECK, b._label.text)
        self.assertIn("Saved", b._label.text)
        b._end_confirm()
        self.assertFalse(b._label.markup)
        self.assertEqual(b._label.text, "Save")

    def test_tints_bg_then_restores(self):
        # Text-only buttons need a colour pop to read the confirm; MDI check glyph would
        # be tofu in the label's Roboto font, so bg tint is the font-safe cue.
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        orig = list(b.bg_color)
        b.flash_confirm("Saved", confirm_color=C.SHAMATHA)
        self.assertEqual(list(b.bg_color), list(C.SHAMATHA))
        b._end_confirm()
        self.assertEqual(list(b.bg_color), orig)

    def test_original_markup_state_restored(self):
        # A button that legitimately uses markup must not have it clobbered off by a confirm.
        from app.ui.theme import C
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        b._label.markup = True                      # pretend this button renders markup
        b.flash_confirm("Saved", icon=None)
        b._end_confirm()
        self.assertTrue(b._label.markup)            # restored, not forced False

    def test_inline_icon_falls_back_when_font_unavailable(self):
        # Without the MDI font, the inline branch must degrade to plain text, not emit a
        # [font=Icons] tag that renders tofu.
        import app.ui.widgets.styled_button as styled_button
        from app.ui.theme import C, Icons
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="Save", bg_color=C.ACCENT)
        orig_flag = styled_button.ICONS_AVAILABLE
        styled_button.ICONS_AVAILABLE = False
        try:
            b.flash_confirm("Saved", icon=Icons.CHECK)
            self.assertNotIn("font=Icons", b._label.text)
            self.assertIn("Saved", b._label.text)
        finally:
            styled_button.ICONS_AVAILABLE = orig_flag

    def test_icon_only_button_morphs_icon(self):
        # Icon-only button (empty text) has its _label off-tree; confirm morphs the icon and
        # must not push confirm text onto the invisible label.
        from app.ui.theme import C, Icons
        from app.ui.widgets.styled_button import StyledButton
        b = StyledButton(text="", icon=Icons.PENCIL, bg_color=C.ACCENT)
        self.assertIsNone(b._label.parent)          # label never added for icon-only
        b.flash_confirm("Saved", icon=Icons.CHECK)
        self.assertEqual(b._icon_label.text, Icons.CHECK)
        self.assertEqual(b._label.text, "")         # confirm text not written to off-tree label
        b._end_confirm()
        self.assertEqual(b._icon_label.text, Icons.PENCIL)
