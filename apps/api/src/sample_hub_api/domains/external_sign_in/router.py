"""Routes for signing in with another service. They work without a session.

The browser carries the sign-in in a cookie, so none of them takes an id.
"""

from collections.abc import Mapping
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from sample_hub_api.domains.external_sign_in import service
from sample_hub_api.domains.external_sign_in.providers import ProviderClient, ProviderFailedError
from sample_hub_api.domains.external_sign_in.schemas import (
    ConfirmedAddressStep,
    EnterAddressStep,
    EnterCodeStep,
    ExternalAccountLink,
    ExternalSignInAddress,
    ExternalSignInAnswer,
    ExternalSignInCode,
    ExternalSignInRequest,
    ExternalSignInStarted,
    ExternalSignInStep,
    LinkAccountStep,
    SignedInStep,
    SignInProviders,
)
from sample_hub_api.shared.auth.attempts import TooManyAttemptsError
from sample_hub_api.shared.auth.codes import CodeExpiredError, WrongCodeError
from sample_hub_api.shared.auth.credentials import WrongCredentialsError
from sample_hub_api.shared.db.accounts import Provider
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.codes import refused_code
from sample_hub_api.shared.http.mailer import RequestMailer
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import (
    CurrentAccount,
    SessionCookie,
    SessionToken,
    TokenCookie,
    get_session_cookie,
    too_many_attempts,
    wrong_credentials,
)

router = APIRouter(prefix="/external-sign-in", tags=["external-sign-in"])


class ExternalSignInCookie(TokenCookie):
    """The cookie of a sign-in that is under way."""

    base_name = "sample_hub_external_sign_in"
    lifetime = service.EXTERNAL_SIGN_IN_LIFETIME


def get_providers(request: Request) -> Mapping[Provider, ProviderClient]:
    providers: Mapping[Provider, ProviderClient] = request.app.state.sign_in_providers
    return providers


def get_flow_cookie(
    cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
) -> ExternalSignInCookie:
    return ExternalSignInCookie(is_secure=cookie.is_secure)


Providers = Annotated[Mapping[Provider, ProviderClient], Depends(get_providers)]
FlowCookie = Annotated[ExternalSignInCookie, Depends(get_flow_cookie)]


def _ended() -> ApiError:
    return ApiError(
        HTTPStatus.GONE, "external_sign_in_ended", "This sign-in cannot go on. Start again"
    )


def get_flow_token(request: Request, cookie: FlowCookie) -> str:
    token = cookie.read(request)
    if not token:
        raise _ended()
    return token


FlowToken = Annotated[str, Depends(get_flow_token)]


def _finish(
    response: Response,
    signed_in: service.SignedIn,
    session_cookie: SessionCookie,
    flow_cookie: ExternalSignInCookie,
) -> SignedInStep:
    session_cookie.set(response, signed_in.token)
    flow_cookie.clear(response)
    return SignedInStep(account=CurrentAccount.model_validate(signed_in.account))


@router.get("/providers")
async def list_sign_in_providers(providers: Providers) -> SignInProviders:
    """The services to offer a button for."""
    return SignInProviders(providers=list(providers))


@router.post("", status_code=HTTPStatus.CREATED)
async def start_external_sign_in(
    request: ExternalSignInRequest,
    response: Response,
    session: DatabaseSession,
    providers: Providers,
    flow_cookie: FlowCookie,
) -> ExternalSignInStarted:
    """Starts a sign-in in this browser and says where it continues.

    A service that this installation is not connected to: 404 with `not_found`.
    """
    client = providers.get(request.provider)
    if client is None:
        raise HTTPException(HTTPStatus.NOT_FOUND, "Not connected to this service")
    url, token = await service.start(session, request.provider, client)
    flow_cookie.set(response, token)
    return ExternalSignInStarted(authorization_url=url)


@router.post("/answer")
async def answer_external_sign_in(
    body: ExternalSignInAnswer,
    response: Response,
    session: DatabaseSession,
    providers: Providers,
    mailer: RequestMailer,
    token: FlowToken,
    flow_cookie: FlowCookie,
    session_cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
    previous_token: SessionToken,
) -> ExternalSignInStep:
    """Takes what the service sent back. `step` says what comes next.

    A known person is signed in. A new one gets an account, but only for an address that is
    confirmed: the code for it, and entering it first if the service sends none, are further steps.
    An answer works once and only in the
    browser that asked for it: otherwise 410 with `external_sign_in_ended`. If the service does not
    confirm who the person is: 502 with `provider_failed`. After 5 emails to one address within an
    hour: 429 with `too_many_attempts`.
    """
    try:
        result = await service.take_answer(
            session,
            providers,
            token=token,
            provider=body.provider,
            code=body.code,
            state=body.state,
            previous_token=previous_token,
        )
    except service.ExternalSignInEndedError as error:
        raise _ended() from error
    except ProviderFailedError as error:
        raise ApiError(HTTPStatus.BAD_GATEWAY, "provider_failed", str(error)) from error
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    if isinstance(result, service.AddressMissing):
        return EnterAddressStep(name=result.name)
    if isinstance(result, service.CodeSent):
        mailer.send_soon(result.email)
        return EnterCodeStep(email=result.email.to)
    if isinstance(result, service.AddressTaken):
        return LinkAccountStep(email=result.email, has_password=result.has_password)
    return _finish(response, result, session_cookie, flow_cookie)


@router.post("/address")
async def enter_external_sign_in_address(
    body: ExternalSignInAddress,
    session: DatabaseSession,
    providers: Providers,
    mailer: RequestMailer,
    token: FlowToken,
) -> EnterCodeStep:
    """Takes the address that the service did not send, and sends a code to it.

    Works again with another address until one is confirmed: the code for the earlier one stops
    working. The answer does not tell whether the address has an account. The limit on emails is the
    one of signing up. A sign-in that waits for no address: 410 with `external_sign_in_ended`.
    """
    try:
        email = await service.enter_address(
            session, providers, token, name=body.name, email=body.email
        )
    except service.ExternalSignInEndedError as error:
        raise _ended() from error
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    mailer.send_soon(email)
    return EnterCodeStep(email=email.to)


@router.post("/code", status_code=HTTPStatus.NO_CONTENT)
async def send_new_external_sign_in_code(
    session: DatabaseSession, mailer: RequestMailer, token: FlowToken
) -> None:
    """Sends a new code, and the old one stops working.

    A sign-in is kept for a day. After that, or once its address is confirmed: 410 with
    `external_sign_in_ended`. The limit on emails is the one of signing up.
    """
    try:
        email = await service.renew_code(session, token)
    except service.ExternalSignInEndedError as error:
        raise _ended() from error
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    mailer.send_soon(email)


@router.post("/confirmation")
async def confirm_external_sign_in(
    body: ExternalSignInCode,
    response: Response,
    session: DatabaseSession,
    token: FlowToken,
    flow_cookie: FlowCookie,
    session_cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
    previous_token: SessionToken,
) -> ConfirmedAddressStep:
    """Confirms the address, and creates the account and signs in to it if the address has none.

    If it has one, `step` is `link_account`. A code works for 15 minutes. A wrong one: 400 with
    `wrong_code`. After 5 wrong ones, and for a code that is too old: 410 with `code_expired`. A
    sign-in that no longer waits for a code: 410 with `external_sign_in_ended`.
    """
    try:
        result = await service.confirm_address(
            session, token, body.code, previous_token=previous_token
        )
    except service.ExternalSignInEndedError as error:
        raise _ended() from error
    except (WrongCodeError, CodeExpiredError) as error:
        raise refused_code(error) from error
    if isinstance(result, service.AddressTaken):
        return LinkAccountStep(email=result.email, has_password=result.has_password)
    return _finish(response, result, session_cookie, flow_cookie)


@router.post("/link")
async def link_external_account(
    body: ExternalAccountLink,
    response: Response,
    session: DatabaseSession,
    token: FlowToken,
    flow_cookie: FlowCookie,
    session_cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
    previous_token: SessionToken,
) -> SignedInStep:
    """Links the other service to the account that has the address, and signs in to it.

    The password is checked as when signing in, with the same answers and the same limit. The owner
    gets an email. If the sign-in was finished, is too old, or its address is another one or not
    confirmed yet: 410 with `external_sign_in_ended`.
    """
    try:
        signed_in = await service.link_account(
            session,
            token,
            body.email,
            body.password.get_secret_value(),
            previous_token=previous_token,
        )
    except service.ExternalSignInEndedError as error:
        raise _ended() from error
    except WrongCredentialsError as error:
        raise wrong_credentials() from error
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    return _finish(response, signed_in, session_cookie, flow_cookie)
