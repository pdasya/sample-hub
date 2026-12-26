"""The emails of signing in with another service."""

from sample_hub_api.shared.email.content import Code, Email


def code_email(to: str, code: str, *, provider: str, valid_minutes: int) -> Email:
    return Email(
        to=to,
        subject=f"{code} is your Sample Hub code",
        heading="Confirm your email",
        body=(
            Code("Your code for Sample Hub", code),
            f"Enter it on the page that opened after you signed in with {provider}. "
            f"It works for {valid_minutes} minutes.",
            "If you did not do this, ignore this email and give the code to nobody.",
        ),
    )


def linked_email(to: str, *, provider: str) -> Email:
    return Email(
        to=to,
        subject=f"{provider} was connected to your Sample Hub account",
        heading=f"{provider} was connected",
        body=(
            f"A {provider} account with this address can now sign in to your Sample Hub account.",
            "If it was not you, someone knows your password and can read your email. Secure your "
            'mailbox first, then set a new password with "Forgot password?" on the sign-in page. '
            f"That also disconnects {provider}.",
        ),
    )
