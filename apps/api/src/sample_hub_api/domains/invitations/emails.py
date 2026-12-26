"""The email with an invitation."""

from sample_hub_api.shared.email.mailer import Email


def invitation_email(to: str, link: str, *, invited_by_email: str, valid_days: int) -> Email:
    """Leaves out the names of the person and the workspace.

    Anyone can sign up and choose both, so a stranger could send a text or a link of their own to
    any address in our name. The page behind the link shows them.
    """
    return Email(
        to=to,
        subject="Invitation to a Sample Hub workspace",
        text=(
            f"{invited_by_email} invites you to a workspace in Sample Hub.\n"
            "\n"
            f"See the invitation, then accept or decline it:\n{link}\n"
            "\n"
            f"It works for {valid_days} days and only with a Sample Hub account for {to}. "
            "You can create one on the way.\n"
            "\n"
            "If you do not know this person, ignore this email.\n"
        ),
    )
