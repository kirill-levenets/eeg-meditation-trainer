"""Text the UI shows for a duration, a count with its noun, a file's place. Kivy-free."""
import os


def format_duration(seconds: int) -> str:
    """Human-friendly duration: seconds if <1m, minutes if <1h, hours otherwise."""
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{m}m {s:02d}s"
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f"{h}h {m:02d}m"


def format_length(minutes: int | None) -> str:
    """A session's length as it is set: '20 min', '1 h', '1 h 30 min', 'No limit' for None."""
    if minutes is None:
        return "No limit"
    hours, rest = divmod(minutes, 60)
    return " ".join(part for part in (f"{hours} h" if hours else "", f"{rest} min" if rest or not hours else "") if part)


def format_window(seconds: float, last: bool) -> str:
    """The stretch of time a graph shows: 'last 2 seconds', 'last minute', 'last 1 h 30 min'; '1 minute' when it isn't
    the `last` one."""
    whole, minutes = round(seconds), round(seconds / 60)
    if whole == 60:
        return "last minute" if last else "1 minute"
    text = (format_count(whole, "second") if whole < 120 else format_count(minutes, "minute") if minutes < 60
            else format_length(minutes))
    return f"last {text}" if last else text


def format_compact(value: float) -> str:
    """A large number in three figures at most: '950', '4.7k', '27k', '1.4M'."""
    for size, unit in ((1e6, "M"), (1e3, "k")):
        if value >= 0.9995 * size:  # what would round to 1000 of the smaller unit
            scaled = value / size
            return f"{scaled:.1f}".removesuffix(".0") + unit if scaled < 9.95 else f"{scaled:.0f}{unit}"
    return f"{value:.0f}"


def format_count(n: int, noun: str) -> str:
    """'1 session', '3 sessions': a count with its noun (a regular one, plural + s), singular for one."""
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def format_path(path: str) -> str:
    """A file's folder with its name on the next line: text wraps at spaces, so a long path broke inside the name."""
    folder, name = os.path.split(path)
    return f"{os.path.join(folder, '')}\n{name}"
