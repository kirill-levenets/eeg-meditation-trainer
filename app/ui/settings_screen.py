"""The Settings screen: its folds in groups, each a section in settings_sections/ that builds its own content and
reports the user's actions through its hooks."""

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from app import android_jni
from app.ui.help_screen import TITLE as HELP_TITLE
from app.ui.hooks import Hook
from app.ui.settings_sections.audio import AudioSection
from app.ui.settings_sections.backup import BackupSection
from app.ui.settings_sections.developer import DeveloperSection
from app.ui.settings_sections.device import DeviceSection
from app.ui.settings_sections.display import DisplaySection
from app.ui.settings_sections.formulas import FormulaSection
from app.ui.settings_sections.profile import ProfileSection
from app.ui.settings_sections.programs import ProgramsSection
from app.ui.settings_sections.theme_choice import ThemeSection
from app.ui.settings_sections.threshold import MetricPicker, ThresholdSlider
from app.ui.settings_sections.timer_sound import TimerSound
from app.ui.theme import C, Icons, S, fill_background
from app.ui.widgets.accordion import ThemedAccordion
from app.ui.widgets.profile_badge import ProfileBadge, title_row
from app.ui.widgets.scroll_jump import ScrollJump


class SettingsScreen(Screen):
    """The folds, each its section, grouped by what the user is doing, the most often changed first (ui-design.md, rule
    17); three hold two each: the threshold and the metric, a session's sounds and the one it ends with, the theme and the
    rest of the display. The help is a screen of its own."""

    on_help = Hook()

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.name = "settings"
        root = BoxLayout(orientation="vertical", padding=(0, S.PAGE_PAD, 0, 0), spacing=S.GAP)
        fill_background(root, C.BG)
        self.profile_badge = ProfileBadge()
        root.add_widget(title_row(self.profile_badge, "Settings", padding=(S.PAGE_PAD, 0)))
        self._settings_scroll = ScrollView()
        self._accordion = ThemedAccordion()
        group, fold = self._accordion.add_group, self._accordion.add_section
        group("Practice")
        threshold = fold("Threshold and metric")
        self.threshold = ThresholdSlider(threshold)
        self.metric = MetricPicker(threshold)
        self.programs = ProgramsSection(fold("Programs"))
        audio = fold("Audio")
        self.audio = AudioSection(audio)
        self.timer_sound = TimerSound(audio)
        self.formulas = FormulaSection(fold("Custom formulas"))
        group("Headset")
        self.device = DeviceSection(fold("Device"))
        group("Appearance")
        display = fold("Display")
        self.theme = ThemeSection(display)
        self.display = DisplaySection(display)
        group("Profile and data")
        self.profile = ProfileSection(fold("User profile"))
        self.backup = BackupSection(fold("Data backup"))
        group("Help")
        self._accordion.add_link(HELP_TITLE, Icons.HELP_CIRCLE_OUTLINE).bind(on_release=lambda *_a: self.on_help())
        if android_jni.debug_build():
            DeveloperSection(fold("Developer tools"))
        self._settings_scroll.add_widget(self._accordion)
        root.add_widget(ScrollJump(self._settings_scroll))
        self.add_widget(root)

    def show_programs(self) -> None:
        """The programs' fold, from the picker beside Start."""
        self.programs.reveal()

    def show_profiles(self) -> None:
        """The profiles' fold, from the profile's circle on any screen."""
        self.profile.reveal()

    def on_pre_enter(self, *args) -> None:
        # The link may have dropped between sessions, with nothing on screen to report it.
        self.device.mark_bt_devices()
        self.profile.refresh_counts()  # sessions saved or deleted since the list was drawn
