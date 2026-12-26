"""The mailer, for a route that sends an email."""

from typing import Annotated

from fastapi import Depends, Request

from sample_hub_api.shared.email.mailer import Mailer


def get_mailer(request: Request) -> Mailer:
    mailer: Mailer = request.app.state.mailer
    return mailer


RequestMailer = Annotated[Mailer, Depends(get_mailer)]
