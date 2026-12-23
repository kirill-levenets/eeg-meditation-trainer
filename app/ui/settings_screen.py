"""The Settings screen: its folds in order, each a section in settings_sections/ that builds its own content and
reports the user's actions through its hooks."""

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from app import android_jni
from app.ui.settings_sections.audio import AudioSection
from app.ui.settings_sections.backup import BackupSection
from app.ui.settings_sections.developer import DeveloperSection
from app.ui.settings_sections.device import DeviceSection
from app.ui.settings_sections.display import DisplaySection
from app.ui.settings_sections.formulas import FormulaSection
from app.ui.settings_sections.help import HelpSection
from app.ui.settings_sections.profile import ProfileSection
from app.ui.settings_sections.theme_choice import ThemeSection
from app.ui.settings_sections.threshold import MetricPicker, ThresholdSlider
from app.ui.settings_sections.timer import TimerSection, TimerSound
from app.ui.theme import C, S, fill_background
from app.ui.widgets.accordion import ThemedAccordion
from app.ui.widgets.profile_badge import ProfileBadge, title_row
from app.ui.widgets.scroll_jump import ScrollJump


class SettingsScreen(Screen):
    """The folds, each its section; Timer and Threshold hold two each, which two owners use: the timer and its end sound,
    the slider and the sound's metric."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.name = "settings"
        root = BoxLayout(orientation="vertical", padding=(0, S.PAGE_PAD, 0, 0))
        fill_background(root, C.BG)
        self.profile_badge = ProfileBadge()
        root.add_widget(title_row(self.profile_badge, "Settings", padding=(S.PAGE_PAD, 0)))
        self._settings_scroll = ScrollView()
        self._accordion = ThemedAccordion()
        fold = self._accordion.add_section
        self.profile = ProfileSection(fold("User Profile", collapsed=False))
        timer = fold("Timer / Program")
        self.timer = TimerSection(timer, saved_formulas=lambda: self.formulas.saved)
        self.timer_sound = TimerSound(timer)
        self.device = DeviceSection(fold("Device"), scroll=self._settings_scroll)
        self.backup = BackupSection(fold("Data Backup"))
        threshold = fold("Threshold")
        self.threshold = ThresholdSlider(threshold)
        self.metric = MetricPicker(threshold)
        self.audio = AudioSection(fold("Audio"))
        self.display = DisplaySection(fold("Display"))
        self.formulas = FormulaSection(fold("Custom Formula"))
        self.theme = ThemeSection(fold("Theme"))
        if android_jni.debug_build():
            DeveloperSection(fold("Developer Tools"))
        HelpSection(fold("Help & Troubleshooting"))
        self._settings_scroll.add_widget(self._accordion)
        root.add_widget(ScrollJump(self._settings_scroll, self._accordion))
        self.add_widget(root)

    def on_pre_enter(self, *args) -> None:
        # The link may have dropped between sessions, with nothing on screen to report it.
        self.device.mark_bt_devices()
        self.profile.refresh_counts()  # sessions saved or deleted since the list was drawn
