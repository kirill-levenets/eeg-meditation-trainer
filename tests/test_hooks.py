"""A widget's hooks: unset ones do nothing, wire() plugs handlers in by name and refuses a name that isn't a hook."""
import ast
import importlib
import pathlib
import pkgutil

import pytest
from kivy.event import EventDispatcher
from kivy.uix.boxlayout import BoxLayout

import app.ui as ui
from app.ui.hooks import Hook, is_wired, wire


class _Panel(BoxLayout):
    on_save = Hook()
    item_count = Hook(default=0)


def test_an_unset_hook_does_nothing_and_returns_its_default():
    panel = _Panel()
    assert panel.on_save("notes") is None
    assert panel.item_count() == 0
    assert not is_wired(panel, "on_save")


def test_wire_plugs_a_handler_in_and_the_widget_calls_it():
    panel, saved = _Panel(), []
    wire(panel, on_save=lambda text: saved.append(text) or True, item_count=lambda: 3)
    assert panel.on_save("notes") is True
    assert saved == ["notes"]
    assert panel.item_count() == 3
    assert is_wired(panel, "on_save")


def test_hooks_belong_to_one_widget():
    wired, bare = _Panel(), _Panel()
    wire(wired, item_count=lambda: 3)
    assert bare.item_count() == 0


def test_wiring_none_unsets_a_hook():
    panel = _Panel()
    wire(panel, item_count=lambda: 3)
    wire(panel, item_count=None)
    assert panel.item_count() == 0
    assert not is_wired(panel, "item_count")


def test_a_name_that_is_no_hook_fails_at_wiring_instead_of_never_firing():
    panel = _Panel()
    with pytest.raises(AttributeError, match=r"_Panel has no hook 'on_sav'"):
        wire(panel, on_sav=print)
    with pytest.raises(AttributeError, match=r"_Panel has no hook 'orientation'"):
        wire(panel, orientation=print)  # a Kivy property is no hook
    with pytest.raises(AttributeError):
        is_wired(panel, "on_sav")


def _clashes(cls: type) -> set[str]:
    """Hooks Kivy would call itself: `on_<property>` on a property change, or a registered event's name."""
    members = {name: v for k in reversed(cls.__mro__) for name, v in vars(k).items()}
    props = {name for name, v in members.items() if type(v).__name__.endswith("Property")}
    events = {e for k in cls.__mro__ for e in vars(k).get("__events__", ())}
    hooks = {name for name, v in members.items() if isinstance(v, Hook)}
    return {h for h in hooks if h in events or (h.startswith("on_") and h[3:] in props)}


def test_a_hook_kivy_would_call_itself_is_caught():
    class _Bad(BoxLayout):
        on_orientation = Hook()  # a property's change handler
        on_touch_down = Hook()  # a registered event

    class _Child(_Bad):
        pass

    assert _clashes(_Bad) == _clashes(_Child) == {"on_orientation", "on_touch_down"}


def test_a_falsy_handler_is_still_the_handler():
    class _Falsy:
        def __call__(self, text):
            return f"saved {text}"

        def __bool__(self):
            return False

    panel = _Panel()
    wire(panel, on_save=_Falsy())
    assert is_wired(panel, "on_save") and panel.on_save("notes") == "saved notes"


def test_no_widget_hook_shadows_a_kivy_property_handler():
    for mod in pkgutil.walk_packages(ui.__path__, "app.ui."):
        module = importlib.import_module(mod.name)
        for cls in vars(module).values():
            if isinstance(cls, type) and issubclass(cls, EventDispatcher) and cls.__module__ == module.__name__:
                assert not _clashes(cls), f"{cls.__name__}: {sorted(_clashes(cls))}"


def test_a_mutable_default_is_refused():
    with pytest.raises(TypeError, match="immutable"):
        Hook(default=[])


def _class_hooks(cls: ast.ClassDef) -> set[str]:
    """The names the class declares as hooks (`on_x = Hook()`)."""
    return {target.id for stmt in cls.body if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call)
            and getattr(stmt.value.func, "id", "") == "Hook" for target in stmt.targets if isinstance(target, ast.Name)}


def _other_meanings(tree: ast.Module) -> set[str]:
    """Names that are something else too: a method, or a plain attribute a class sets on itself."""
    names = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    for cls in (node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)):
        own = _class_hooks(cls)
        names |= {node.attr for node in ast.walk(cls) if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
                  and isinstance(node.value, ast.Name) and node.value.id == "self" and node.attr not in own}
    return names


def _guarded_by_is_wired(node: ast.Attribute, parent: ast.AST) -> bool:
    """`x.on_y if is_wired(x, "on_y") else ...`: the app's handler, read only once it is plugged in."""
    test = getattr(parent, "test", None)
    return (isinstance(parent, ast.IfExp) and parent.body is node and isinstance(test, ast.Call)
            and getattr(test.func, "id", "") == "is_wired" and len(test.args) == 2
            and isinstance(test.args[1], ast.Constant) and test.args[1].value == node.attr)


def _inherited_hooks(trees) -> dict[str, set[str]]:
    """Each class name's hooks, its own and its bases' (by name, across the trees)."""
    classes = {cls.name: cls for tree in trees for cls in ast.walk(tree) if isinstance(cls, ast.ClassDef)}

    def hooks(name: str, seen: frozenset = frozenset()) -> set[str]:
        cls = classes.get(name)
        if cls is None or name in seen:
            return set()
        bases = [base.id if isinstance(base, ast.Name) else getattr(base, "attr", "") for base in cls.bases]
        return _class_hooks(cls).union(*(hooks(base, seen | {name}) for base in bases))

    return {name: hooks(name) for name in classes}


def _hook_reads_not_called(tree: ast.Module, unambiguous: set[str], inherited: dict[str, set[str]]) -> list[int]:
    """Lines that read a hook as a value instead of calling it, unless `is_wired` guards it: through `self`, one of its
    class's hooks, inherited ones too; through another object, a hook name that means nothing else (an AST can't tell
    its type)."""
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    own = {}
    for cls in (node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)):
        for node in ast.walk(cls):
            own[node] = inherited.get(cls.name, set())  # an inner class's walk comes later and wins
    lines = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load)):
            continue
        through_self = isinstance(node.value, ast.Name) and node.value.id == "self"
        if node.attr not in (own.get(node, set()) if through_self else unambiguous):
            continue
        parent = parents[node]
        if not (isinstance(parent, ast.Call) and parent.func is node) and not _guarded_by_is_wired(node, parent):
            lines.append(node.lineno)
    return lines


def _unambiguous_hooks(trees) -> set[str]:
    hooks = {name for tree in trees for cls in ast.walk(tree) if isinstance(cls, ast.ClassDef) for name in _class_hooks(cls)}
    return hooks - set().union(*(_other_meanings(tree) for tree in trees))


def test_no_widget_reads_its_hook_as_a_value():
    """A hook read before wire() is the unset no-op for good (#169: the label list's bin, bound while the list was
    built, did nothing): a hook is called at the time it fires, by its widget or anyone else."""
    trees = {path: ast.parse(path.read_text(encoding="utf-8"))
             for path in sorted(pathlib.Path(ui.__file__).resolve().parent.parent.rglob("*.py"))}
    unambiguous, inherited = _unambiguous_hooks(trees.values()), _inherited_hooks(trees.values())
    assert len(unambiguous) > 20  # most hooks are checked through any object too
    found = {path.name: lines for path, tree in trees.items()
             if (lines := _hook_reads_not_called(tree, unambiguous, inherited))}
    assert found == {}


def test_the_hook_read_check_finds_a_hook_bound_as_a_value():
    tree = ast.parse("class Picker:\n    on_delete = Hook()\n    def build(self):\n        act = self.on_delete\n"
                     "        self.on_delete(1)\n")
    assert _hook_reads_not_called(tree, set(), _inherited_hooks([tree])) == [4]
    sub = ast.parse("class Base:\n    on_pick = Hook()\n\nclass Row(Base):\n    def build(self):\n        act = self.on_pick\n")
    assert _hook_reads_not_called(sub, set(), _inherited_hooks([sub])) == [6]  # a base class's hook, read in a subclass
    other = ast.parse("class Graph:\n    on_series = Hook()\n\ndef plug(graph):\n    keep = graph.on_series\n"
                      "    ok = graph.on_series if is_wired(graph, 'on_series') else None\n"
                      "    graph.on_series(1)\n")
    assert _hook_reads_not_called(other, _unambiguous_hooks([other]), {}) == [5]  # through another object; guarded passes
    flow = ast.parse("class Row:\n    on_load = Hook()\n\nclass Flow:\n    def on_load(self):\n        pass\n"
                     "\ndef plug(row, flow):\n    wire(row, on_load=flow.on_load)\n")
    assert _hook_reads_not_called(flow, _unambiguous_hooks([flow]), _inherited_hooks([flow])) == []  # a method of that name is no hook read
