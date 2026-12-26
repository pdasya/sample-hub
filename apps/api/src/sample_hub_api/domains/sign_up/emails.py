"""The emails of signing up.

They leave out the name that was entered: anyone can enter any text there and have it sent to a
stranger.
"""

from sample_hub_api.shared.email.content import Code, Email


def code_email(to: str, code: str, *, valid_minutes: int) -> Email:
    return Email(
        to=to,
        subject=f"{code} is your Sample Hub code",
        heading="Confirm your email",
        body=(
            Code("Your code for signing up to Sample Hub", code),
            f"Enter it on the page where you signed up. It works for {valid_minutes} minutes.",
            "If you did not sign up, ignore this email and give the code to nobody. Without it, "
            "no account is created.",
        ),
    )


def account_exists_email(to: str, ways: str) -> Email:
    """`ways` says how the account signs in, such as "your password"."""
    return Email(
        to=to,
        subject="You already have a Sample Hub account",
        heading="You already have an account",
        body=(
            "Someone tried to sign up to Sample Hub with this email address, but it already has "
            f"an account. If it was you, sign in with {ways} instead.",
            "If it was not you, ignore this email. Your account has not changed.",
        ),
    )
