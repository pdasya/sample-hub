"""Routes for inviting people into a workspace and for answering an invitation."""

from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from uuid import UUID

from fastapi import APIRouter, HTTPException

from sample_hub_api.domains.invitations import service
from sample_hub_api.domains.invitations.schemas import (
    Answer,
    InvitationAnswer,
    InvitationAnswered,
    InvitationDetails,
    InvitationView,
    NewInvitation,
    OpenInvitation,
)
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.auth.attempts import TooManyAttemptsError
from sample_hub_api.shared.db.workspaces import Invitation
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount, too_many_attempts
from sample_hub_api.shared.http.workspace import ManagedWorkspace, OpenWorkspace

router = APIRouter(tags=["invitations"])


@router.post("/workspaces/{workspace_id}/invitations", status_code=HTTPStatus.CREATED)
async def invite_member(
    body: NewInvitation, access: ManagedWorkspace, actor: SignedInAccount, session: DatabaseSession
) -> OpenInvitation:
    """Sends an email with a link that works for 7 days.

    An open invitation of the same address is replaced, and its link stops working. Only for owners.
    403 with `forbidden` also for a personal workspace, which nobody else can join. 409 with
    `already_member`. After 5 emails to one address within an hour, the ones with codes included:
    429 with `too_many_attempts`. After 50 invitations by one person within a day: 429 with
    `too_many_invitations`. The answer does not say whether the address has an account.
    """
    with _refusals():
        invitation = await service.invite(session, actor, access.workspace, body.email, body.role)
    return _open_invitation(invitation, actor.name, has_expired=False)


@router.get("/workspaces/{workspace_id}/invitations")
async def list_workspace_invitations(
    access: OpenWorkspace, session: DatabaseSession
) -> list[OpenInvitation]:
    """The invitations that nobody has answered or revoked. Empty for a personal workspace.

    Without those that expired more than 30 days ago.
    """
    return [
        _open_invitation(invitation, invited_by_name, has_expired=has_expired)
        for invitation, has_expired, invited_by_name in await service.list_open_invitations(
            session, access.workspace.id
        )
    ]


@router.delete(
    "/workspaces/{workspace_id}/invitations/{invitation_id}", status_code=HTTPStatus.NO_CONTENT
)
async def revoke_invitation(
    invitation_id: UUID, access: ManagedWorkspace, actor: SignedInAccount, session: DatabaseSession
) -> None:
    """Its link stops working at once. Only for owners. 404 also if it was answered already."""
    with _refusals():
        await service.revoke(session, actor.id, access.workspace.id, invitation_id)


@router.get("/invitations/{invitation_id}")
async def get_invitation(invitation_id: UUID, session: DatabaseSession) -> InvitationView:
    """Works without signing in, for everyone who has the link. The id cannot be guessed. 404
    for an unknown one, and 422 for a link that was cut off.
    """
    with _refusals():
        found = await service.find_invitation(session, invitation_id)
    invitation, has_expired, workspace_name, invited_by_name, invited_by_email = found
    if invitation.outcome is not None:
        return InvitationView(state=invitation.outcome, details=None)
    if has_expired:
        return InvitationView(state="expired", details=None)
    return InvitationView(
        state="open",
        details=InvitationDetails(
            email=invitation.email,
            workspace_name=workspace_name,
            role=Role(invitation.role),
            invited_by_name=invited_by_name,
            invited_by_email=invited_by_email,
            expires_at=invitation.expires_at,
        ),
    )


@router.post("/invitations/{invitation_id}/answer")
async def answer_invitation(
    invitation_id: UUID, body: InvitationAnswer, account: SignedInAccount, session: DatabaseSession
) -> InvitationAnswered:
    """Accepting makes the person a member at once.

    403 with `wrong_account` if the account has another address than the invited one. 410 with
    `invitation_ended` if it was answered, revoked, replaced or has expired.
    """
    with _refusals():
        if body.answer == Answer.DECLINE:
            await service.decline(session, account, invitation_id)
            return InvitationAnswered(workspace_id=None)
        workspace_id = await service.accept(session, account, invitation_id)
    return InvitationAnswered(workspace_id=workspace_id)


def _open_invitation(
    invitation: Invitation, invited_by_name: str, *, has_expired: bool
) -> OpenInvitation:
    return OpenInvitation(
        id=invitation.id,
        email=invitation.email,
        role=Role(invitation.role),
        invited_by_name=invited_by_name,
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
        has_expired=has_expired,
        email_sent_at=invitation.email_sent_at,
    )


@contextmanager
def _refusals() -> Iterator[None]:
    try:
        yield
    except service.PersonalWorkspaceError as error:
        raise HTTPException(
            HTTPStatus.FORBIDDEN, "Nobody can be invited into a personal workspace"
        ) from error
    except service.NotAllowedError as error:
        raise HTTPException(HTTPStatus.FORBIDDEN, "The role does not allow this") from error
    except service.InvitationNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such invitation") from error
    except service.AlreadyMemberError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "already_member", "This person is a member already"
        ) from error
    except service.WrongAccountError as error:
        raise ApiError(
            HTTPStatus.FORBIDDEN, "wrong_account", "The invitation is for another address"
        ) from error
    except service.InvitationEndedError as error:
        raise ApiError(
            HTTPStatus.GONE, "invitation_ended", "The invitation does not work any more"
        ) from error
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    except service.TooManyInvitationsError as error:
        raise ApiError(
            HTTPStatus.TOO_MANY_REQUESTS,
            "too_many_invitations",
            str(error),
            headers={"Retry-After": str(error.retry_after_s)},
        ) from error
