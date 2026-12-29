"""The states a tick of a session is classified as. A closed set: the engine picks one, the session's statistics count
them, the Session screen shows them."""
from enum import StrEnum


class MindState(StrEnum):
    """Each by the name the Session screen shows; none is stored, so a name can change. Distraction and Sinking are the
    original Vernihor app's terms, and the names of the graph lines that set them."""

    FOCUS = "Stable focus"
    SUBTLE = "Subtle distraction"
    DISTRACTED = "Distraction"
    SINKING = "Sinking"
    NEUTRAL = "Neutral"
