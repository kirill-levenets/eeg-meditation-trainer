from kivy.clock import Clock

from app.ui.hooks import wire
from app.ui.theme import Icons
from app.ui.widgets.styled_button import StyledButton
from app.ui.widgets.user_picker import UserPickerForm


def _form(**hooks) -> UserPickerForm:
    form = UserPickerForm()
    wire(form, **hooks)
    return form


def _height(panel) -> float:
    """The panel's height once laid out: it takes what it shows at Kivy's next layout, as its form does."""
    Clock.tick()
    return panel.height


def _row_button(form: UserPickerForm, text: str) -> StyledButton:
    return next(w for w in form._list.rows.walk(restrict=True) if isinstance(w, StyledButton) and w.text == text)


def test_form_create_callback_fires_with_typed_name():
    received = []
    form = _form(on_create=lambda name: received.append(("create", name)), on_pick=lambda uid: received.append(("pick", uid)))
    form._name_input.text = "  Alice  "
    form._on_create_pressed()
    assert received == [("create", "Alice")]


def test_form_create_blocked_for_short_name():
    received = []
    form = _form(on_create=lambda name: received.append(("create", name)), on_pick=lambda uid: received.append(("pick", uid)))
    form._name_input.text = "A"
    form._on_create_pressed()
    assert received == []
    err = form._prompt.label.text.lower()
    assert "at least 2" in err or "too short" in err


def test_form_existing_panel_hidden_when_no_users():
    form = _form()
    form.populate_users([])
    assert not form._list.children and _height(form._list) == 0


def test_form_existing_panel_shown_when_users_exist():
    form = _form()
    form.populate_users([{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}])
    assert form._list.children and _height(form._list) > 0


def test_form_pick_existing_callback_fires():
    received = []
    form = _form(on_pick=lambda uid: received.append(uid))
    form.populate_users([{"id": 7, "name": "Charlie"}])
    _row_button(form, "Charlie").dispatch("on_release")
    assert received == [7]


def test_show_duplicate_error_populates_inline_region():
    form = _form()
    form.show_duplicate_error(user_id=42, name="Alice")
    assert form._prompt.children and _height(form._prompt) > 0
    assert "Alice" in form._prompt.label.text


def test_use_existing_button_fires_pick_callback():
    received = []
    form = _form(on_pick=lambda uid: received.append(uid))
    form.show_duplicate_error(user_id=99, name="Dana")
    form._prompt.use_existing.dispatch("on_release")
    assert received == [99]


def test_use_existing_clears_error_region():
    form = _form()
    form.show_duplicate_error(user_id=42, name="Alice")
    assert form._prompt.children and _height(form._prompt) > 0
    form._prompt.use_existing.dispatch("on_release")
    assert not form._prompt.children and _height(form._prompt) == 0


def test_change_name_button_clears_error_region():
    form = _form()
    form.show_duplicate_error(user_id=1, name="X")
    form._prompt.change_name.dispatch("on_release")
    assert not form._prompt.children and _height(form._prompt) == 0


def test_clear_resets_input_and_error():
    form = _form()
    form._name_input.text = "abc"
    form.show_duplicate_error(user_id=1, name="X")
    form.clear()
    assert form._name_input.text == ""
    assert not form._prompt.children and _height(form._prompt) == 0


def test_typing_filters_existing_profiles_list():
    form = _form()
    form.populate_users([
        {"id": 1, "name": "Alice"},
        {"id": 2, "name": "Bob"},
        {"id": 3, "name": "Alfred"},
    ])
    # Empty input → all 3 visible
    assert "(3)" in form._list.header.text

    form._name_input.text = "al"  # case-insensitive substring
    # Two matches: "Alice", "Alfred"
    assert "(2)" in form._list.header.text
    assert form._list.children and _height(form._list) > 0
    assert "matches" in form._list.header.text.lower()


def test_typing_unique_name_collapses_dropdown():
    form = _form()
    form.populate_users([{"id": 1, "name": "Alice"}])
    form._name_input.text = "Bob"
    # No matches → panel hidden
    assert not form._list.children and _height(form._list) == 0


def test_clearing_input_restores_full_list():
    form = _form()
    form.populate_users([
        {"id": 1, "name": "Alice"},
        {"id": 2, "name": "Bob"},
    ])
    form._name_input.text = "xyz"
    assert not form._list.children and _height(form._list) == 0
    form._name_input.text = ""
    assert form._list.children and _height(form._list) > 0
    assert "(2)" in form._list.header.text


def test_rows_show_a_count_and_a_delete_only_with_those_hooks_wired():
    form = _form()
    form.populate_users([{"id": 3, "name": "Eve"}])
    assert [w.text for w in form._list.rows.walk(restrict=True) if isinstance(w, StyledButton)] == ["Eve"]
    deleted = []
    wire(form, on_count=lambda uid: uid * 2, on_delete=deleted.append)
    form.redraw()
    buttons = [w for w in form._list.rows.walk(restrict=True) if isinstance(w, StyledButton)]
    assert [(b.text, b.icon) for b in buttons] == [("Eve (6 sessions)", ""), ("", Icons.DELETE)]
    buttons[1].dispatch("on_release")
    assert deleted == [3]


def test_a_valid_name_after_a_duplicate_offer_drops_the_offer():
    created = []
    form = _form(on_create=created.append)
    form.show_duplicate_error(user_id=5, name="Ann")
    form._name_input.text = "Anna"
    form._on_create_pressed()
    assert created == ["Anna"] and form._prompt.offered is None and not form._prompt.children
