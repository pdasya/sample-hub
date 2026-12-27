import { useQuery } from "@tanstack/react-query";
import type { ComponentProps } from "react";

import { apiQuery, type Schema } from "@shared/api";
import { Badge } from "@shared/ui/badge";
import { LoadFailedState, LoadingState } from "@shared/ui/screen-states";

import { SERIES_STRINGS } from "../config/strings";

type CellStatus = Schema<"CellStatus">;
type Attempt = Schema<"CellAttemptSummary">;

const STRINGS = SERIES_STRINGS.cell;

const BADGES: Record<CellStatus, ComponentProps<typeof Badge>["variant"]> = {
  done: "success",
  in_progress: "info",
  to_do: "outline",
  redo: "warning",
  skipped: "neutral",
};

const StatusBadge = ({ status }: { status: CellStatus }) => (
  <Badge variant={BADGES[status]}>{SERIES_STRINGS.statuses[status]}</Badge>
);

const PersonAndDate = ({
  label,
  person,
  time,
  formatTime,
}: {
  label: string;
  person: string | null;
  time: string | null;
  formatTime: (time: Date) => string;
}) => (
  <>
    <dt className="text-(--color-zinc-600)">{label}</dt>
    <dd className="m-0 min-w-0 wrap-anywhere">
      <bdi>{person ?? STRINGS.unknownPerson}</bdi>
      <span className="block text-xs text-(--color-zinc-600)">
        {time === null ? (
          STRINGS.unknownDate
        ) : (
          <time dateTime={time}>{formatTime(new Date(time))}</time>
        )}
      </span>
    </dd>
  </>
);

const AttemptItem = ({
  attempt,
  showState,
}: {
  attempt: Attempt;
  showState: boolean;
}) => (
  <li className="flex flex-col gap-1.5">
    {(showState || attempt.is_main) && (
      <p className="m-0 flex flex-wrap items-baseline gap-x-2">
        {showState && (
          <span className="font-medium">
            {SERIES_STRINGS.statuses[attempt.state]}
          </span>
        )}
        {attempt.is_main && (
          <span className="text-xs text-(--color-zinc-600)">
            {STRINGS.main}
          </span>
        )}
      </p>
    )}
    {attempt.redo_reason !== null && (
      <p className="m-0 wrap-anywhere whitespace-pre-line">
        <bdi>{attempt.redo_reason}</bdi>
      </p>
    )}
    <dl className="m-0 grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-2.5 gap-y-1.5">
      <PersonAndDate
        label={STRINGS.performedBy}
        person={attempt.performed_by}
        time={attempt.started_at}
        formatTime={STRINGS.startedOn}
      />
      {attempt.confirmed_at !== null && (
        <PersonAndDate
          label={STRINGS.confirmedBy}
          person={attempt.confirmed_by}
          time={attempt.confirmed_at}
          formatTime={STRINGS.date}
        />
      )}
    </dl>
  </li>
);

const LIST =
  "m-0 flex list-none flex-col gap-3 p-0 [&>li+li]:border-t [&>li+li]:border-(--color-zinc-100) [&>li+li]:pt-3";

/** Of one piece, or of the whole sample or batch. The newest first, history folded up below. */
const Attempts = ({
  attempts,
  status,
}: {
  attempts: Attempt[];
  /** The one that stands above them. */
  status: CellStatus | null;
}) => {
  const valid = attempts.filter((attempt) => !attempt.is_in_history);
  const history = attempts.filter((attempt) => attempt.is_in_history);

  return (
    <>
      {valid.length > 0 && (
        <ul className={LIST}>
          {valid.map((attempt) => (
            <AttemptItem
              key={attempt.id}
              attempt={attempt}
              // A skipped step can have attempts too.
              showState={valid.length > 1 || attempt.state !== status}
            />
          ))}
        </ul>
      )}
      {history.length > 0 && (
        <details>
          <summary className="cursor-pointer text-(--color-zinc-700)">
            {STRINGS.history(history.length)}
          </summary>
          <p className="mt-1.5 mb-3 text-xs text-(--color-zinc-600)">
            {STRINGS.historyExplanation}
          </p>
          <ul className={LIST}>
            {history.map((attempt) => (
              <AttemptItem key={attempt.id} attempt={attempt} showState />
            ))}
          </ul>
        </details>
      )}
    </>
  );
};

const PieceItem = ({ piece }: { piece: Schema<"CellPieceSummary"> }) => (
  <li
    className={`flex flex-col gap-2.5 rounded-lg border p-3 ${piece.decides_status ? "border-(--color-zinc-500)" : ""}`}
  >
    <div className="flex items-start justify-between gap-2">
      <div className="min-w-0">
        <h3 className="m-0 font-mono text-xs font-semibold wrap-anywhere">
          <bdi>{piece.label}</bdi>
        </h3>
        {piece.cut_from !== null && (
          <p className="m-0 text-xs wrap-anywhere text-(--color-zinc-600)">
            {STRINGS.cutFrom} <bdi>{piece.cut_from}</bdi>
          </p>
        )}
      </div>
      {piece.status === null ? (
        <Badge variant="neutral">{STRINGS.replaced}</Badge>
      ) : (
        <StatusBadge status={piece.status} />
      )}
    </div>
    {piece.decides_status && (
      <p className="m-0 text-xs font-medium">{STRINGS.decidesStatus}</p>
    )}
    <Attempts attempts={piece.attempts} status={piece.status} />
  </li>
);

const WaitsFor = ({
  waitsFor,
  steps,
}: {
  waitsFor: string[];
  steps: Schema<"SeriesStepSummary">[];
}) => (
  <p className="m-0 wrap-anywhere">
    {waitsFor.length === 0
      ? STRINGS.canBeDone
      : STRINGS.waitsFor(
          steps.filter(({ id }) => waitsFor.includes(id)).map((s) => s.name),
        )}
  </p>
);

const Loaded = ({
  cell,
  step,
  steps,
}: {
  cell: Schema<"MatrixCellDetails">;
  step: Schema<"SeriesStepSummary">;
  steps: Schema<"SeriesStepSummary">[];
}) => {
  const { done_on: doneOn } = step;
  const emptyText =
    doneOn === "sample" || doneOn === "synthesis"
      ? cell.attempts.length === 0 && STRINGS.noAttempts
      : cell.pieces.length === 0 && STRINGS.noPieces[doneOn];

  return (
    <>
      {cell.status === "skipped" && (
        <p className="m-0">{STRINGS.skippedExplanation}</p>
      )}
      {cell.waits_for !== null && cell.status !== "in_progress" && (
        <WaitsFor waitsFor={cell.waits_for} steps={steps} />
      )}
      {cell.synthesis !== null && (
        <p className="m-0 wrap-anywhere">
          {STRINGS.synthesis(cell.synthesis.sample_count)}{" "}
          <bdi className="font-mono text-xs">{cell.synthesis.label}</bdi>
        </p>
      )}
      {emptyText !== false && (
        <p className="m-0 text-(--color-zinc-600)">{emptyText}</p>
      )}
      <Attempts attempts={cell.attempts} status={cell.status} />
      {cell.pieces.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-2.5 p-0">
          {cell.pieces.map((piece) => (
            <PieceItem key={piece.id} piece={piece} />
          ))}
        </ul>
      )}
    </>
  );
};

export const CellDetails = ({
  path,
  step,
  steps,
  matrixStatus,
}: {
  path: {
    workspace_id: string;
    series_id: string;
    sample_id: string;
    step_id: string;
  };
  step: Schema<"SeriesStepSummary">;
  steps: Schema<"SeriesStepSummary">[];
  /** Shown until the details are loaded, which can be newer than the matrix. */
  matrixStatus: CellStatus;
}) => {
  const {
    data: cell,
    error,
    refetch,
  } = useQuery(
    apiQuery(
      "/api/workspaces/{workspace_id}/series/{series_id}/samples/{sample_id}/steps/{step_id}",
      { params: { path } },
    ),
  );

  return (
    <div className="flex flex-col gap-3 text-[13px]">
      <StatusBadge status={cell?.status ?? matrixStatus} />
      {cell !== undefined && <Loaded cell={cell} step={step} steps={steps} />}
      {cell === undefined &&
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
