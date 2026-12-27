import { useQuery } from "@tanstack/react-query";
import { LockIcon } from "lucide-react";
import { Link, useParams } from "react-router";

import { workspacePaths } from "@shared/config";
import { Button } from "@shared/ui/button";
import { PageHeading } from "@shared/ui/layout";
import {
  EmptyState,
  LoadFailedState,
  LoadingState,
} from "@shared/ui/screen-states";

import { NEW_SAMPLES_STRINGS } from "../config/strings";
import { seriesQuery } from "../model/requests";
import { NewSamplesForm } from "./new-samples-form";

const STRINGS = NEW_SAMPLES_STRINGS;

export const NewSamplesPage = () => {
  const { workspaceId = "", seriesId = "" } = useParams();
  const paths = workspacePaths(workspaceId);
  const {
    data: series,
    error,
    refetch,
  } = useQuery(seriesQuery(workspaceId, seriesId));
  const reload = () => {
    void refetch();
  };

  if (series === undefined) {
    return (
      <div className="flex flex-col gap-4">
        <PageHeading title={STRINGS.title} />
        {error === null ? (
          <LoadingState />
        ) : (
          <LoadFailedState error={error} onRetry={reload} />
        )}
      </div>
    );
  }
  const back = (
    <Button asChild variant="outline">
      <Link to={paths.oneSeries(series.id)}>{STRINGS.back}</Link>
    </Button>
  );

  return (
    <div className="flex flex-col gap-4">
      <nav
        aria-label={STRINGS.path}
        className="text-[13px] wrap-anywhere text-(--color-zinc-600)"
      >
        <Link to={paths.series} className="text-inherit hover:underline">
          {STRINGS.allSeries}
        </Link>
        <span aria-hidden="true"> / </span>
        <Link
          to={paths.oneSeries(series.id)}
          className="text-inherit hover:underline"
        >
          {series.name}
        </Link>
        <span aria-hidden="true"> / </span>
        <span aria-current="page" className="text-foreground">
          {STRINGS.title}
        </span>
      </nav>
      <PageHeading title={STRINGS.title} subtitle={STRINGS.subtitle} />
      {!series.can_edit ? (
        <EmptyState icon={LockIcon} {...STRINGS.viewer} action={back} />
      ) : series.parameters.length === 0 ? (
        <EmptyState {...STRINGS.noParameters} action={back} />
      ) : (
        // Another series starts with an empty form.
        <NewSamplesForm
          key={series.id}
          workspaceId={workspaceId}
          series={series}
          onReload={reload}
        />
      )}
    </div>
  );
};
