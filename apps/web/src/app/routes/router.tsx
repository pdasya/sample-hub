import { createBrowserRouter } from "react-router";

import { NotBuiltPage } from "@/pages/not-built";
import { NotFoundPage } from "@/pages/not-found";
import { PATHS } from "@/shared/config";

import { APP_STRINGS } from "../config/strings";
import { AppLayout } from "../layout/app-layout";
import { MODULE_LINKS } from "../layout/navigation";

const { screens, moduleNames } = APP_STRINGS;

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [
      { path: PATHS.home, element: <NotBuiltPage title={screens.home} /> },
      { path: PATHS.series, element: <NotBuiltPage title={screens.series} /> },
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
]);
