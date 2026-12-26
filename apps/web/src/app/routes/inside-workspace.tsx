import { useQuery } from "@tanstack/react-query";
import { Fragment, type ReactNode } from "react";
import { Navigate, Outlet, useParams } from "react-router";

import type { Schema } from "@shared/api";
import { workspacePaths } from "@shared/config";
import {
  ErrorState,
  LoadFailedState,
  LoadingState,
  NoAccessState,
} from "@shared/ui/screen-states";

import { workspacesQuery } from "../layout/open-workspace";

const WithWorkspaces = ({
  children,
}: {
  children: (workspaces: Schema<"WorkspaceSummary">[]) => ReactNode;
}) => {
  const { data, error, refetch } = useQuery(workspacesQuery);

  if (data !== undefined) {
    return children(data);
  }

  return error === null ? (
    <LoadingState />
  ) : (
    <LoadFailedState
      error={error}
      onRetry={() => {
        void refetch();
      }}
    />
  );
};

/**
 * Shows a screen only for a workspace that the person can open. It only chooses the screen: what a
 * person may see is checked by the API on every request.
 */
export const InsideWorkspace = () => {
  const { workspaceId } = useParams();

  return (
    <WithWorkspaces>
      {(workspaces) =>
        workspaces.some(({ id }) => id === workspaceId) ? (
          // Another workspace starts with fresh screens, without what was typed in this one.
          <Fragment key={workspaceId}>
            <Outlet />
          </Fragment>
        ) : (
          <NoAccessState />
        )
      }
    </WithWorkspaces>
  );
};

/** The address without a workspace, for example after signing in. */
export const ToPersonalWorkspace = () => (
  <WithWorkspaces>
    {(workspaces) => {
      const personal = workspaces.find(({ is_personal }) => is_personal);

      return personal === undefined ? (
        <ErrorState />
      ) : (
        <Navigate to={workspacePaths(personal.id).home} replace />
      );
    }}
  </WithWorkspaces>
);
