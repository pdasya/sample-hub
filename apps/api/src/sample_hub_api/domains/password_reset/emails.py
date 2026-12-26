"""The emails of resetting a password."""

from sample_hub_api.shared.email.content import Code, Email


def code_email(to: str, code: str, *, valid_minutes: int) -> Email:
    return Email(
        to=to,
        subject=f"{code} is your Sample Hub code",
        heading="Set a new password",
        body=(
            Code("Your code for a new Sample Hub password", code),
            "Enter it on the page where you asked for a new password. "
            f"It works for {valid_minutes} minutes.",
            "If you did not ask for it, ignore this email and give the code to nobody. Without it, "
            "your password stays as it is.",
        ),
    )


def no_password_email(to: str, ways: str) -> Email:
    """`ways` says how the account signs in, such as "Google"."""
    return Email(
        to=to,
        subject="Your Sample Hub account has no password",
        heading="Your account has no password",
        body=(
            "Someone asked for a new password for your Sample Hub account. It has no password: it "
            f"signs in with {ways}. If it was you, choose that on the sign-in page.",
            "If it was not you, ignore this email. Your account has not changed.",
        ),
    )


def password_changed_email(to: str) -> Email:
    return Email(
        to=to,
        subject="Your Sample Hub password was changed",
        heading="Your password was changed",
        body=(
            "The password of your Sample Hub account was changed with a code sent to this address, "
            "and all other browsers were signed out. If Google or ORCID was connected, it was "
            "disconnected and asks for the new password once.",
            "If it was not you, someone can read your email. Secure your mailbox first, then set a "
            'new password with "Forgot password?" on the sign-in page.',
        ),
    )
