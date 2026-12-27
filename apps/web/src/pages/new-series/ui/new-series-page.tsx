import { useQuery } from "@tanstack/react-query";
import { LockIcon } from "lucide-react";
import { Link, useParams } from "react-router";

import { type Schema, useWorkspace } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { Button } from "@shared/ui/button";
import { PageHeading } from "@shared/ui/layout";
import {
  EmptyState,
  LoadFailedState,
  LoadingState,
} from "@shared/ui/screen-states";

import { NEW_SERIES_STRINGS } from "../config/strings";
import {
  quantitiesQuery,
  stepTemplatesQuery,
  stepTypesQuery,
} from "../model/requests";
import { NewSeriesForm } from "./new-series-form";

const STRINGS = NEW_SERIES_STRINGS;

const LoadedForm = ({
  workspace,
}: {
  workspace: Schema<"WorkspaceSummary">;
}) => {
  const templates = useQuery(stepTemplatesQuery(workspace.id));
  const quantities = useQuery(quantitiesQuery);
  const stepTypes = useQuery(stepTypesQuery(workspace.id));
  const error = templates.error ?? quantities.error ?? stepTypes.error;

  if (
    templates.data !== undefined &&
    quantities.data !== undefined &&
    stepTypes.data !== undefined
  ) {
    return (
      <NewSeriesForm
        workspace={workspace}
        templates={templates.data}
        quantities={quantities.data}
        stepTypes={stepTypes.data}
      />
    );
  }

  return error === null ? (
    <LoadingState />
  ) : (
    <LoadFailedState
      error={error}
      onRetry={() => {
        void templates.refetch();
        void quantities.refetch();
        void stepTypes.refetch();
      }}
    />
  );
};

export const NewSeriesPage = () => {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);

  if (workspace === undefined) {
    return <LoadingState />;
  }
  const seriesPath = workspacePaths(workspace.id).series;

  return (
    <div className="flex flex-col gap-4">
      <nav
        aria-label={STRINGS.path}
        className="text-[13px] text-(--color-zinc-600)"
      >
        <Link to={seriesPath} className="text-inherit hover:underline">
          {STRINGS.allSeries}
        </Link>
        <span aria-hidden="true"> / </span>
        <span aria-current="page" className="text-foreground">
          {STRINGS.title}
        </span>
      </nav>
      <PageHeading title={STRINGS.title} subtitle={STRINGS.subtitle} />
      {workspace.can_edit ? (
        <LoadedForm workspace={workspace} />
      ) : (
        <EmptyState
          icon={LockIcon}
          title={STRINGS.viewer.title}
          explanation={STRINGS.viewer.explanation}
          action={
            <Button asChild variant="outline">
              <Link to={seriesPath}>{STRINGS.viewer.back}</Link>
            </Button>
          }
        />
      )}
    </div>
  );
};
