import { useQuery } from "@tanstack/react-query";
import { PlusIcon } from "lucide-react";
import { Link, useParams } from "react-router";

import { apiQuery, type Schema } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { Button } from "@shared/ui/button";
import { PageHeading } from "@shared/ui/layout";
import {
  EmptyState,
  LoadFailedState,
  LoadingState,
} from "@shared/ui/screen-states";

import { SERIES_STRINGS } from "../config/strings";
import { MatrixWithPanel } from "./matrix-with-panel";
import { StatusLegend } from "./status-mark";

const summary = ({ samples, completion }: Schema<"SeriesMatrix">) => {
  const dropped = samples.filter(
    ({ drop_reason: dropReason }) => dropReason !== null,
  ).length;

  return [
    SERIES_STRINGS.sampleCount(samples.length),
    ...(dropped > 0 ? [SERIES_STRINGS.droppedCount(dropped)] : []),
    ...(completion.percent === null
      ? []
      : [SERIES_STRINGS.percentDone(completion.percent)]),
  ].join(" · ");
};

const Matrix = ({ matrix }: { matrix: Schema<"SeriesMatrix"> }) => {
  if (matrix.samples.length === 0) {
    return <EmptyState {...SERIES_STRINGS.noSamples} />;
  }

  return (
    <>
      {matrix.steps.length === 0 ? (
        <p className="m-0 text-(--color-zinc-700)">{SERIES_STRINGS.noSteps}</p>
      ) : (
        <StatusLegend />
      )}
      {/* Another series starts at its first sample, without a chosen cell. */}
      <MatrixWithPanel key={matrix.series.id} matrix={matrix} />
    </>
  );
};

export const SeriesPage = () => {
  const { workspaceId = "", seriesId = "" } = useParams();
  const {
    data: matrix,
    error,
    refetch,
  } = useQuery(
    apiQuery("/api/workspaces/{workspace_id}/series/{series_id}/matrix", {
      params: { path: { workspace_id: workspaceId, series_id: seriesId } },
    }),
  );
  const formula = matrix?.series.formula ?? null;

  return (
    <div className="flex flex-col gap-3.5">
      <nav
        aria-label={SERIES_STRINGS.breadcrumb}
        className="text-[13px] print:hidden"
      >
        <Link
          to={workspacePaths(workspaceId).series}
          className="text-(--color-zinc-600) underline underline-offset-4 hover:text-foreground"
        >
          {SERIES_STRINGS.allSeries}
        </Link>
      </nav>
      <PageHeading
        title={matrix?.series.name ?? SERIES_STRINGS.title}
        status={
          formula !== null && (
            <span className="font-mono text-base font-medium wrap-anywhere text-(--color-zinc-700)">
              {formula}
            </span>
          )
        }
        {...(matrix && { subtitle: summary(matrix) })}
        {...(matrix?.series.can_edit === true && {
          actions: (
            <Button asChild variant="outline">
              <Link to={workspacePaths(workspaceId).newSamples(seriesId)}>
                <PlusIcon aria-hidden="true" />
                {SERIES_STRINGS.addSamples}
              </Link>
            </Button>
          ),
        })}
      />
      {matrix !== undefined && <Matrix matrix={matrix} />}
      {matrix === undefined &&
        (error === null ? (
          <LoadingState />
        ) : (
          <LoadFailedState
            error={error}
            onRetry={() => {
              void refetch();
            }}
          />
        ))}
    </div>
  );
};
