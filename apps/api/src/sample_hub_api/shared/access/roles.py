"""What each role may do in a workspace. This table is the only place that says it."""

from collections.abc import Mapping
from enum import StrEnum, auto
from types import MappingProxyType


class Role(StrEnum):
    """The role of a person in one workspace. It says nothing about any other workspace."""

    OWNER = auto()
    EDITOR = auto()
    VIEWER = auto()


class Action(StrEnum):
    VIEW = auto()
    # Adding and changing data. Which series someone may change is decided per series on top of it.
    EDIT = auto()
    # The workspace itself: its members and their roles.
    MANAGE = auto()


ALLOWED_ACTIONS: Mapping[Role, frozenset[Action]] = MappingProxyType(
    {
        Role.OWNER: frozenset({Action.VIEW, Action.EDIT, Action.MANAGE}),
        Role.EDITOR: frozenset({Action.VIEW, Action.EDIT}),
        Role.VIEWER: frozenset({Action.VIEW}),
    }
)


def may(role: Role, action: Action) -> bool:
    return action in ALLOWED_ACTIONS[role]
