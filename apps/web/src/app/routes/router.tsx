import { createBrowserRouter } from "react-router";

import { NotBuiltPage } from "@pages/not-built";
import { NotFoundPage } from "@pages/not-found";
import { PasswordResetPage } from "@pages/password-reset";
import { SignInPage } from "@pages/sign-in";
import { SignUpPage } from "@pages/sign-up";
import { UnexpectedErrorPage } from "@pages/unexpected-error";
import { PATHS } from "@shared/config";
import { BarePage } from "@shared/ui/layout";

import { APP_STRINGS } from "../config/strings";
import { AppLayout } from "../layout/app-layout";
import { MODULE_LINKS } from "../layout/navigation";
import { SignedInOnly } from "./signed-in-only";

const { screens, moduleNames } = APP_STRINGS;

const pageError = (
  <BarePage>
    <UnexpectedErrorPage />
  </BarePage>
);

export const router = createBrowserRouter([
  { path: PATHS.signIn, element: <SignInPage />, errorElement: pageError },
  { path: PATHS.signUp, element: <SignUpPage />, errorElement: pageError },
  {
    path: PATHS.resetPassword,
    element: <PasswordResetPage />,
    errorElement: pageError,
  },
  {
    element: (
      <SignedInOnly>
        <AppLayout />
      </SignedInOnly>
    ),
    errorElement: pageError,
    children: [
      {
        // Below the layout, so that the navigation stays when a screen fails.
        errorElement: <UnexpectedErrorPage />,
        children: [
          { path: PATHS.home, element: <NotBuiltPage title={screens.home} /> },
          {
            path: PATHS.series,
            element: <NotBuiltPage title={screens.series} />,
          },
          {
            path: PATHS.members,
            element: <NotBuiltPage title={screens.members} />,
          },
          {
            path: PATHS.samples,
            element: <NotBuiltPage title={screens.samples} />,
          },
          {
            path: PATHS.compare,
            element: <NotBuiltPage title={screens.compare} />,
          },
          ...MODULE_LINKS.map(({ id, path }) => ({
            path,
            element: <NotBuiltPage title={moduleNames[id]} />,
          })),
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);
