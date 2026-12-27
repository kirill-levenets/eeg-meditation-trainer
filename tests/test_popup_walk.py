"""The screen-wide checks see every popup the app opens: each title in the app's source is one the walk shows, so a new
popup fails here until tests/_popups.py opens it."""
import ast
import re
from collections.abc import Iterator
from pathlib import Path

from tests._popups import POPUPS
from tests._views import VIEWS

_APP = Path(__file__).resolve().parent.parent / "app"
# Opened by views of their own in tests/_views.py, which carry on into their states.
_OWN_VIEWS = {"label list": "Label 12 sessions", "segment dialog": "Segment 2", "start dialog": "What Start runs",
              "battery alert": "Locked-screen sessions"}


def _title_of(call: ast.Call, place: int) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == "title"),
                call.args[place] if len(call.args) > place else None)


def _named(name: str, module: Path) -> str:
    return f"{module.name}:{name}" if name.startswith("_") else name  # a private name is its module's


def _called(call: ast.Call, module: Path) -> str:
    called = ast.unparse(call.func)
    if called.endswith((".info", ".confirm")) and not called.endswith(("_ctx.info", "_ctx.confirm")):
        return ""  # the logger's
    return _named(called.rpartition(".")[2], module)


def _texts(expr: ast.expr, scope: ast.AST) -> Iterator[str]:
    """A regex for each title `expr` can be: a text, one with values in it, a choice of two, a local given one."""
    match expr:
        case ast.Constant(value=str(text)):
            yield re.escape(text)
        case ast.JoinedStr(values=parts):
            yield "".join(re.escape(p.value) if isinstance(p, ast.Constant) else ".+" for p in parts)
        case ast.IfExp(body=one, orelse=other):
            yield from _texts(one, scope)
            yield from _texts(other, scope)
        case ast.Name(id=name):
            for node in ast.walk(scope):
                if isinstance(node, ast.Assign):
                    yield from _assigned(node.targets[0], node.value, name, scope)


def _assigned(target: ast.expr, value: ast.expr, name: str, scope: ast.AST) -> Iterator[str]:
    if isinstance(value, ast.IfExp):
        yield from _assigned(target, value.body, name, scope)
        yield from _assigned(target, value.orelse, name, scope)
    elif isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple):
        for one, its in zip(target.elts, value.elts, strict=True):
            yield from _assigned(one, its, name, scope)
    elif isinstance(target, ast.Name) and target.id == name:
        yield from _texts(value, scope)


def _titles() -> tuple[set[str], set[str]]:
    """(a regex for each title a popup is given, the calls whose title couldn't be read). What takes a title
    and hands it on (`make_message_popup`, a class with a `title` field) is followed to its own callers."""
    modules = {path: ast.parse(path.read_text()) for path in sorted(_APP.rglob("*.py"))}
    classes = [cls for tree in modules.values() for cls in ast.walk(tree) if isinstance(cls, ast.ClassDef)]
    functions = [(fn, path) for path, tree in modules.items() for fn in ast.walk(tree) if isinstance(fn, ast.FunctionDef)]
    makes = {fn: cls.name for cls in classes for fn in cls.body if getattr(fn, "name", "") == "__init__"}
    takes = {"ThemedPopup": 0, "info": 0, "confirm": 0, "Notice": 0}  # name -> the place of its title
    for cls in classes:
        fields = [f.target.id for f in cls.body if isinstance(f, ast.AnnAssign)]
        if "title" in fields:
            takes[cls.name] = fields.index("title")
    calls = [(fn, path, call) for fn, path in functions for call in ast.walk(fn) if isinstance(call, ast.Call)]
    known = 0
    while known != len(takes):
        known = len(takes)
        for fn, path, call in calls:
            params = [a.arg for a in fn.args.args if a.arg != "self"]
            title = _title_of(call, takes[_called(call, path)]) if _called(call, path) in takes else None
            if isinstance(title, ast.Name) and title.id in params:
                takes[makes.get(fn) or _named(fn.name, path)] = params.index(title.id)
    found, unread = set(), set()
    constants = [(node, path, call) for path, tree in modules.items() for node in tree.body if isinstance(node, ast.Assign)
                 for call in ast.walk(node) if isinstance(call, ast.Call)]
    for scope, path, call in (*calls, *constants):
        title = _title_of(call, takes[_called(call, path)]) if _called(call, path) in takes else None
        if title is None:
            continue
        texts = set(_texts(title, scope))
        found |= texts
        # A parameter, a field and a name matched out of an event came from a call that is read itself.
        given = {n.arg for n in ast.walk(scope) if isinstance(n, ast.arg)} | {
            n.name for n in ast.walk(scope) if isinstance(n, ast.MatchAs)}
        if not texts and not isinstance(title, ast.Attribute) and getattr(title, "id", None) not in given:
            unread.add(ast.unparse(call)[:80])
    return found, unread


def test_every_popup_of_the_app_is_in_the_walk():
    assert set(_OWN_VIEWS) <= {where for where, _build, _states in VIEWS}
    shown = {title for title, _opens in POPUPS} | set(_OWN_VIEWS.values())
    titles, unread = _titles()
    assert not unread
    assert len(titles) > 30  # it reads the source as it is written today
    missing = {title for title in titles if not any(re.fullmatch(title, text) for text in shown)}
    assert not missing, f"open these in tests/_popups.py: {sorted(missing)}"
