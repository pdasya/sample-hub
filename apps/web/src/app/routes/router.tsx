import { createBrowserRouter, generatePath } from "react-router";

import { PROVIDERS } from "@features/external-sign-in";
import { AnswerPage, FinishPage } from "@pages/external-sign-in";
import { InvitationPage } from "@pages/invitation";
import { MembersPage } from "@pages/members";
import { NewSamplesPage } from "@pages/new-samples";
import { NewSeriesPage } from "@pages/new-series";
import { NotBuiltPage } from "@pages/not-built";
import { NotFoundPage } from "@pages/not-found";
import { PasswordResetPage } from "@pages/password-reset";
import { SeriesPage } from "@pages/series";
import { SeriesListPage } from "@pages/series-list";
import { SignInPage } from "@pages/sign-in";
import { SignUpPage } from "@pages/sign-up";
import { UnexpectedErrorPage } from "@pages/unexpected-error";
import { PATHS } from "@shared/config";
import { BarePage } from "@shared/ui/layout";

import { APP_STRINGS } from "../config/strings";
import { AppLayout } from "../layout/app-layout";
import { MODULE_LINKS } from "../layout/navigation";
import { WORKSPACE_PATTERNS } from "../layout/open-workspace";
import { InsideWorkspace, ToPersonalWorkspace } from "./inside-workspace";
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
    path: PATHS.finishExternalSignIn,
    element: <FinishPage />,
    errorElement: pageError,
  },
  ...PROVIDERS.map((provider) => ({
    path: generatePath(PATHS.externalAnswer, { provider }),
    element: <AnswerPage provider={provider} />,
    errorElement: pageError,
  })),
  {
    path: PATHS.resetPassword,
    element: <PasswordResetPage />,
    errorElement: pageError,
  },
  {
    path: PATHS.invitation,
    element: <InvitationPage />,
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
          { path: PATHS.home, element: <ToPersonalWorkspace /> },
          {
            element: <InsideWorkspace />,
            children: [
              {
                path: WORKSPACE_PATTERNS.home,
                element: <NotBuiltPage title={screens.home} />,
              },
              {
                path: WORKSPACE_PATTERNS.series,
                element: <SeriesListPage />,
              },
              {
                path: WORKSPACE_PATTERNS.newSeries,
                element: <NewSeriesPage />,
              },
              {
                path: WORKSPACE_PATTERNS.oneSeries(":seriesId"),
                element: <SeriesPage />,
              },
              {
                path: WORKSPACE_PATTERNS.newSamples(":seriesId"),
                element: <NewSamplesPage />,
              },
              {
                path: WORKSPACE_PATTERNS.members,
                element: <MembersPage />,
              },
              {
                path: WORKSPACE_PATTERNS.samples,
                element: <NotBuiltPage title={screens.samples} />,
              },
              {
                path: WORKSPACE_PATTERNS.compare,
                element: <NotBuiltPage title={screens.compare} />,
              },
              ...MODULE_LINKS.map(({ id }) => ({
                path: `${WORKSPACE_PATTERNS.modules}/${id}`,
                element: <NotBuiltPage title={moduleNames[id]} />,
              })),
            ],
          },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);
