import type { components } from "./schema";

type ErrorBody = components["schemas"]["ErrorResponse"];

/** The codes of the API, and two for answers that did not come from it. */
type ApiErrorCode = ErrorBody["code"] | "network_error" | "unexpected_response";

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

interface ApiErrorFields {
  code: ApiErrorCode;
  message: string;
  details?: ErrorBody["details"];
}

export const networkError = () =>
  new ApiError(0, {
    code: "network_error",
    message: "The server could not be reached",
  });

export const unexpectedResponse = (status: number) =>
  new ApiError(status, {
    code: "unexpected_response",
    message: "The response is not in the API's format",
  });

const isErrorBody = (body: unknown): body is ErrorBody => {
  if (typeof body !== "object" || body === null) {
    return false;
  }
  const { code, message, details } = body as Partial<ErrorBody>;

  return (
    typeof code === "string" &&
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
