"""Settings → Data Backup: the backup and restore buttons and the last backup's status."""

from app.ui.hooks import Hook
from app.ui.theme import C, F, S, ThemedLabel, fit_height_to_text, message_label
from app.ui.widgets.styled_button import StyledButton, danger_button

SOUND_NOTE = "Custom sound files are not included in a backup."


class BackupSection:
    """Builds the section's content into `section` and reports the user's actions through its hooks."""

    on_backup = Hook()
    on_restore = Hook()

    def __init__(self, section) -> None:
        note = ThemedLabel(text=SOUND_NOTE, font_size=F.SMALL, color=C.TEXT_SECONDARY, size_hint_y=None, halign="left")
        fit_height_to_text(note)
        backup_btn = StyledButton(text="Backup database", bg_color=C.ACCENT, bg_pressed=C.ACCENT_DIM, font_size=F.BODY,
                                  size_hint_y=None, height=S.TOUCH)
        restore_btn = danger_button("Restore database")
        self._status = message_label(0, font_size=F.SMALL, color=C.TEXT_MUTED, halign="left")
        backup_btn.bind(on_release=lambda *_a: self.on_backup())
        restore_btn.bind(on_release=lambda *_a: self.on_restore())
        for widget in (note, backup_btn, restore_btn, self._status):
            section.add_widget(widget)

    def show_status(self, text: str) -> None:
        self._status.text = text
