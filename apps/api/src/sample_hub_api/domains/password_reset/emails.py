"""The emails of resetting a password."""

from sample_hub_api.shared.email.mailer import Email


def code_email(to: str, code: str, *, valid_minutes: int) -> Email:
    return Email(
        to=to,
        subject=f"{code} is your Sample Hub code",
        text=(
            f"Your code for a new Sample Hub password: {code}\n"
            "\n"
            "Enter it on the page where you asked for a new password. "
            f"It works for {valid_minutes} minutes.\n"
            "\n"
            "If you did not ask for it, ignore this email and give the code to nobody. Without it, "
            "your password stays as it is.\n"
        ),
    )


def password_changed_email(to: str) -> Email:
    return Email(
        to=to,
        subject="Your Sample Hub password was changed",
        text=(
            "The password of your Sample Hub account was changed with a code sent to this address, "
            "and all other browsers were signed out.\n"
            "\n"
            "If it was not you, someone can read your email. Secure your mailbox first, then set a "
            'new password with "Forgot password?" on the sign-in page.\n'
        ),
    )
