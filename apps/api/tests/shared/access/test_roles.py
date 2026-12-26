import pytest

from sample_hub_api.shared.access.roles import Action, Role, may

# Written out once more on purpose: a changed right has to be changed here too.
EXPECTED = {
    (Role.OWNER, Action.VIEW): True,
    (Role.OWNER, Action.EDIT): True,
    (Role.OWNER, Action.MANAGE): True,
    (Role.EDITOR, Action.VIEW): True,
    (Role.EDITOR, Action.EDIT): True,
    (Role.EDITOR, Action.MANAGE): False,
    (Role.VIEWER, Action.VIEW): True,
    (Role.VIEWER, Action.EDIT): False,
    (Role.VIEWER, Action.MANAGE): False,
}


@pytest.mark.parametrize("role", Role)
@pytest.mark.parametrize("action", Action)
def test_table_of_roles_and_actions(role: Role, action: Action) -> None:
    assert may(role, action) is EXPECTED[role, action]
