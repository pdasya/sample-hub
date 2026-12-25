import { createBrowserRouter } from "react-router";

import { NotBuiltPage } from "@/pages/not-built";
import { NotFoundPage } from "@/pages/not-found";
import { UnexpectedErrorPage } from "@/pages/unexpected-error";
import { PATHS } from "@/shared/config";

import { APP_STRINGS } from "../config/strings";
import { AppLayout } from "../layout/app-layout";
import { MODULE_LINKS } from "../layout/navigation";

const { screens, moduleNames } = APP_STRINGS;

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    errorElement: (
      <main className="min-h-dvh bg-(--color-zinc-50) px-4 pt-6 lg:px-8">
        <UnexpectedErrorPage />
      </main>
    ),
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
