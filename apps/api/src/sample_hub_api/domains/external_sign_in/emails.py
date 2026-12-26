"""The email of signing in with another service."""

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
