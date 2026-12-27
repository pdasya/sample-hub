import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router";

import { type Schema, useWorkspace } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { PageHeading } from "@shared/ui/layout";
import {
  EmptyState,
  LoadFailedState,
  LoadingState,
} from "@shared/ui/screen-states";

import { SERIES_STRINGS } from "../config/strings";
import { matrixQuery } from "../model/queries";
import { AccessDialog } from "./access-dialog";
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
  } = useQuery(matrixQuery(workspaceId, seriesId));
  // Nobody else can open a personal space.
  const isShared = useWorkspace(workspaceId)?.is_personal === false;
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
        {...(matrix &&
          isShared && {
            actions: (
              <AccessDialog
                key={matrix.series.id}
                workspaceId={workspaceId}
                series={matrix.series}
              />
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
