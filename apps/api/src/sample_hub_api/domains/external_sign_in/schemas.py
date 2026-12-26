"""Requests and responses of signing in with another service."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from sample_hub_api.shared.db.accounts import Provider
from sample_hub_api.shared.http.sign_in import CurrentAccount
from sample_hub_api.shared.schemas import (
    CodeText,
    EmailAddress,
    NameText,
    PasswordText,
    ResponseModel,
)


class SignInProviders(ResponseModel):
    """The services that this installation is connected to."""

    providers: list[Provider]


class ExternalSignInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Provider


class ExternalSignInStarted(ResponseModel):
    """The browser goes to `authorization_url`, a page of the other service."""

    authorization_url: str


class ExternalSignInAnswer(BaseModel):
    """What the other service added to the address of the web app."""

    model_config = ConfigDict(extra="forbid")

    provider: Provider
    code: Annotated[str, Field(min_length=1, max_length=2048)]
    state: Annotated[str, Field(max_length=2048)]


class ExternalSignInAddress(BaseModel):
    """The name that others will see here, and the address to confirm."""

    model_config = ConfigDict(extra="forbid")

    name: NameText
    email: EmailAddress


class ExternalSignInCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CodeText


class ExternalAccountLink(BaseModel):
    """`email` is the address from the step before, and `password` the one of its account here."""

    model_config = ConfigDict(extra="forbid")

    email: EmailAddress
    password: PasswordText


class SignedInStep(ResponseModel):
    """Done. The answer also sets the cookie of the session."""

    step: Literal["signed_in"] = "signed_in"
    account: CurrentAccount


class EnterAddressStep(ResponseModel):
    """The service sends no address, so the person enters it. `name` is null if it sent none."""

    step: Literal["enter_address"] = "enter_address"
    name: str | None


class EnterCodeStep(ResponseModel):
    """A code was sent to `email`, because the service does not vouch for this address."""

    step: Literal["enter_code"] = "enter_code"
    email: str


class LinkAccountStep(ResponseModel):
    """`email` already has an account, which first has to be signed in to.

    `has_password` is false if that account signs in only with another service.
    """

    step: Literal["link_account"] = "link_account"
    email: str
    has_password: bool


ExternalSignInStep = Annotated[
    SignedInStep | EnterAddressStep | EnterCodeStep | LinkAccountStep, Field(discriminator="step")
]
ConfirmedAddressStep = Annotated[SignedInStep | LinkAccountStep, Field(discriminator="step")]
