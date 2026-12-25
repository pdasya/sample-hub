import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { ApiError, ApiErrorCode } from "../api";
import { SHARED_STRINGS } from "../config";
import { ChangeFailedAlert } from "./change-failed-alert";

const STRINGS = SHARED_STRINGS.failedChange;
const SECRET = "INVENTED-01 has S = 200 µV/K";

afterEach(cleanup);

test.each([
  [ApiErrorCode.NotSignedIn, 401, STRINGS.notSignedIn],
  [ApiErrorCode.Forbidden, 403, STRINGS.forbidden],
  [ApiErrorCode.EditConflict, 409, STRINGS.editConflict],
  [ApiErrorCode.NotFound, 404, STRINGS.notFound],
  [ApiErrorCode.ValidationError, 422, STRINGS.invalid],
  [ApiErrorCode.NetworkError, 0, STRINGS.lostConnection],
  [ApiErrorCode.InternalError, 500, STRINGS.other],
] as const)("%s has a text of its own", (code, status, texts) => {
  const error = new ApiError(status, { code, message: SECRET });
  render(<ChangeFailedAlert error={error} onReload={vi.fn()} />);

  const alert = screen.getByRole("alert");
  expect(alert.textContent).toContain(texts.title);
  expect(alert.textContent).toContain(texts.explanation);
  expect(alert.textContent).not.toContain(SECRET);
});

test("only an edit conflict offers to load the current version", () => {
  const reload = vi.fn();
  const { rerender } = render(
    <ChangeFailedAlert
      error={
        new ApiError(409, { code: ApiErrorCode.EditConflict, message: "" })
      }
      onReload={reload}
    />,
  );
  fireEvent.click(
    screen.getByRole("button", { name: STRINGS.editConflict.reload }),
  );

  expect(reload).toHaveBeenCalledExactlyOnceWith();

  rerender(<ChangeFailedAlert error={new Error(SECRET)} onReload={reload} />);

  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.getByRole("alert").textContent).toContain(STRINGS.other.title);
});
