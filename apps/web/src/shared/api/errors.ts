import type { components } from "./schema";

type ErrorBody = components["schemas"]["ErrorResponse"];

/** The codes of the API, and two for answers that did not come from it. */
export enum ApiErrorCode {
  NotSignedIn = "not_signed_in",
  WrongCredentials = "wrong_credentials",
  TooManyAttempts = "too_many_attempts",
  TooManyCodes = "too_many_codes",
  WrongCode = "wrong_code",
  CodeExpired = "code_expired",
  Forbidden = "forbidden",
  NotFound = "not_found",
  EditConflict = "edit_conflict",
  NameTaken = "name_taken",
  ParameterHasValues = "parameter_has_values",
  TooManyParameters = "too_many_parameters",
  LabelsTaken = "labels_taken",
  LastOwner = "last_owner",
  AlreadyMember = "already_member",
  WrongAccount = "wrong_account",
  InvitationEnded = "invitation_ended",
  TooManyInvitations = "too_many_invitations",
  ExternalSignInEnded = "external_sign_in_ended",
  ProviderFailed = "provider_failed",
  ValidationError = "validation_error",
  HttpError = "http_error",
  InternalError = "internal_error",
  NetworkError = "network_error",
  UnexpectedResponse = "unexpected_response",
}

const API_ERROR_CODES = new Set<unknown>(Object.values(ApiErrorCode));

/**
 * Every failed request ends as this error. Choose the text by `code`: `message` is English for
 * developers and is not shown.
 */
export class ApiError extends Error {
  readonly code: ApiErrorCode;
  /** 0 if no answer arrived. */
  readonly status: number;
  readonly details: ErrorBody["details"];

  constructor(status: number, { code, message, details }: ApiErrorFields) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details ?? [];
  }
}

export const hasCode = (error: unknown, code: ApiErrorCode) =>
  error instanceof ApiError && error.code === code;

/** The details of a request that the API found wrong. Empty if it failed for another reason. */
export const readDetails = (error: Error | null) =>
  error instanceof ApiError && error.code === ApiErrorCode.ValidationError
    ? error.details
    : [];

interface ApiErrorFields {
  code: ApiErrorCode;
  message: string;
  details?: ErrorBody["details"];
}

export const networkError = () =>
  new ApiError(0, {
    code: ApiErrorCode.NetworkError,
    message: "The server could not be reached",
  });

export const unexpectedResponse = (status: number) =>
  new ApiError(status, {
    code: ApiErrorCode.UnexpectedResponse,
    message: "The response is not in the API's format",
  });

const isErrorBody = (body: unknown): body is ApiErrorFields => {
  if (typeof body !== "object" || body === null) {
    return false;
  }
  const { code, message, details } = body as Partial<ApiErrorFields>;

  return (
    API_ERROR_CODES.has(code) &&
    typeof message === "string" &&
    Array.isArray(details)
  );
};

/** A proxy in front of the API answers in a format of its own. */
export const toApiError = async (response: Response): Promise<ApiError> => {
  const text = await response.text();
  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch {
    body = undefined;
  }

  return isErrorBody(body)
    ? new ApiError(response.status, body)
    : unexpectedResponse(response.status);
};
