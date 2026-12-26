"""What each role may do in a workspace or a series. This table is the only place that says it."""

from collections.abc import Mapping
from enum import StrEnum, auto
from types import MappingProxyType


class Role(StrEnum):
    """The role of a person in one workspace or one series. It says nothing about any other.

    The highest comes first.
    """

    OWNER = auto()
    EDITOR = auto()
    VIEWER = auto()


class Action(StrEnum):
    VIEW = auto()
    # Adding and changing data. The role in a workspace is enough to create a series, but changing
    # one needs a role in it, see `shared/access/series.py`.
    EDIT = auto()
    # Who has access: the members of a workspace and their roles, or who sees and changes a series.
    MANAGE = auto()


ALLOWED_ACTIONS: Mapping[Role, frozenset[Action]] = MappingProxyType(
    {
        Role.OWNER: frozenset({Action.VIEW, Action.EDIT, Action.MANAGE}),
        Role.EDITOR: frozenset({Action.VIEW, Action.EDIT}),
        Role.VIEWER: frozenset({Action.VIEW}),
    }
)


def roles_that_may(action: Action) -> list[Role]:
    return [role for role in Role if may(role, action)]


def may(role: Role, action: Action) -> bool:
    return action in ALLOWED_ACTIONS[role]
