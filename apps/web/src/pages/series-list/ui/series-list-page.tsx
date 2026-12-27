import { useQuery } from "@tanstack/react-query";
import { PlusIcon } from "lucide-react";
import { Link, useParams } from "react-router";

import { apiQuery, type Schema, sessionQuery, useWorkspace } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { Button } from "@shared/ui/button";
import { PageHeading } from "@shared/ui/layout";
import {
  EmptyState,
  LoadFailedState,
  LoadingState,
} from "@shared/ui/screen-states";

import { SERIES_LIST_STRINGS } from "../config/strings";
import { SeriesCard } from "./series-card";

const NewSeriesButton = ({
  workspace: { id, can_edit: canEdit },
}: {
  workspace: Schema<"WorkspaceSummary">;
}) =>
  canEdit && (
    <Button asChild>
      <Link to={workspacePaths(id).newSeries}>
        <PlusIcon aria-hidden="true" />
        {SERIES_LIST_STRINGS.newSeries}
      </Link>
    </Button>
  );

const SeriesList = ({
  workspace,
}: {
  workspace: Schema<"WorkspaceSummary">;
}) => {
  const { id, is_personal: isPersonal } = workspace;
  const { data: account } = useQuery(sessionQuery);
  const {
    data: series,
    error,
    refetch,
  } = useQuery(
    apiQuery("/api/workspaces/{workspace_id}/series", {
      params: { path: { workspace_id: id } },
    }),
  );

  if (series === undefined) {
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
  }

  if (series.length === 0) {
    // The API does not tell that there are closed series, so in a shared space the text allows both.
    return (
      <EmptyState
        {...(isPersonal
          ? SERIES_LIST_STRINGS.empty
          : SERIES_LIST_STRINGS.emptyShared)}
        action={<NewSeriesButton workspace={workspace} />}
      />
    );
  }

  return (
    <ul className="m-0 grid list-none grid-cols-[repeat(auto-fill,minmax(min(18rem,100%),1fr))] gap-3 p-0">
      {series.map((one) => (
        <SeriesCard
          key={one.id}
          series={one}
          isMine={one.owner.account_id === account?.id}
          isShared={!isPersonal}
        />
      ))}
    </ul>
  );
};

export const SeriesListPage = () => {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);

  return (
    <div className="flex flex-col gap-4">
      <PageHeading
        title={SERIES_LIST_STRINGS.title}
        subtitle={SERIES_LIST_STRINGS.subtitle}
        actions={workspace && <NewSeriesButton workspace={workspace} />}
      />
      {workspace === undefined ? (
        <LoadingState />
      ) : (
        <SeriesList workspace={workspace} />
      )}
    </div>
  );
};
