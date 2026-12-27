import { XIcon } from "lucide-react";
import { type ReactNode, useEffect, useId, useRef } from "react";

import type { Schema } from "@shared/api";
import { Button } from "@shared/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@shared/ui/sheet";

import { SERIES_STRINGS } from "../config/strings";
import { useMediaQuery } from "../lib/use-media-query";
import { CellDetails } from "./cell-details";
import type { ChosenCell } from "./chosen-cell";
import { NO_UNIT } from "./matrix-columns";

const STRINGS = SERIES_STRINGS.cell;

/** The width from which the matrix keeps enough room beside the panel, that of `xl:`. */
const ROOM_FOR_BOTH = "(min-width: 80rem)";

const TITLE = "m-0 text-base font-semibold wrap-anywhere";

const describeValues = (
  parameters: Schema<"SeriesParameterSummary">[],
  values: Schema<"SampleValue">[],
) =>
  parameters.flatMap(({ id, name, unit }) => {
    const value = values.find(({ parameter_id }) => parameter_id === id)?.value;

    return value === undefined
      ? []
      : [`${name} = ${value}${unit === NO_UNIT ? "" : ` ${unit}`}`];
  });

/** Beside the matrix, which stays usable: another cell can be chosen while the panel is open. */
const SidePanel = ({
  cell,
  title,
  onClose,
  children,
}: {
  /** A new object each time a cell is chosen, also for the same one. */
  cell: ChosenCell;
  title: ReactNode;
  onClose: () => void;
  children: ReactNode;
}) => {
  const panel = useRef<HTMLElement>(null);
  const titleId = useId();

  useEffect(() => {
    panel.current?.focus({ preventScroll: true });
  }, [cell]);

  return (
    <aside
      ref={panel}
      aria-labelledby={titleId}
      tabIndex={-1}
      onKeyDown={({ key }) => {
        if (key === "Escape") {
          onClose();
        }
      }}
      className="relative flex max-h-[max(24rem,calc(100dvh-13rem))] w-84 flex-none flex-col gap-3 overflow-y-auto rounded-xl border bg-card p-4 text-card-foreground shadow-card outline-none print:hidden"
    >
      <div className="flex items-start justify-between gap-2">
        <h2 id={titleId} className={TITLE}>
          {title}
        </h2>
        <Button
          variant="ghost"
          size="icon"
          aria-label={STRINGS.close}
          onClick={onClose}
          className="-mt-1.5 -mr-1.5 flex-none"
        >
          <XIcon aria-hidden="true" />
        </Button>
      </div>
      {children}
    </aside>
  );
};

/** What was done in one cell of the matrix. Below `ROOM_FOR_BOTH` it lies over the page. */
export const CellPanel = ({
  workspaceId,
  matrix: { series, steps, samples },
  cell,
  isOpen,
  onClose,
  onClosed,
}: {
  workspaceId: string;
  matrix: Schema<"SeriesMatrix">;
  cell: ChosenCell;
  isOpen: boolean;
  onClose: () => void;
  /** After the panel over the page has gone and no longer holds the focus. */
  onClosed: () => void;
}) => {
  const { sampleId, stepId } = cell;
  const hasRoom = useMediaQuery(ROOM_FOR_BOTH);
  const isOpenNow = useRef(isOpen);

  useEffect(() => {
    isOpenNow.current = isOpen;
  }, [isOpen]);

  const sample = samples.find(({ id }) => id === sampleId);
  const step = series.steps.find(({ id }) => id === stepId);
  const status =
    sample?.cells[steps.findIndex(({ id }) => id === stepId)]?.status;

  // Someone may have removed one of them since the cell was chosen.
  if (sample === undefined || step === undefined || status === undefined) {
    return null;
  }

  const title = (
    <>
      <bdi className="block font-mono text-sm">{sample.label}</bdi>
      <bdi className="block">{step.name}</bdi>
    </>
  );
  const values = describeValues(series.parameters, sample.values);
  const content = (
    <>
      {values.length > 0 && (
        <p className="m-0 text-[13px] wrap-anywhere text-(--color-zinc-600)">
          {values.join(", ")}
        </p>
      )}
      {sample.drop_reason !== null && (
        <p className="m-0 text-[13px] wrap-anywhere">
          <span className="font-medium">{SERIES_STRINGS.dropped}:</span>{" "}
          <bdi>{sample.drop_reason}</bdi>
        </p>
      )}
      <CellDetails
        path={{
          workspace_id: workspaceId,
          series_id: series.id,
          sample_id: sampleId,
          step_id: stepId,
        }}
        step={step}
        steps={series.steps}
        matrixStatus={status}
      />
    </>
  );
  const key = `${sampleId} ${stepId}`;

  if (hasRoom) {
    return (
      isOpen && (
        // Another cell starts at the top of the panel.
        <SidePanel key={key} cell={cell} title={title} onClose={onClose}>
          {content}
        </SidePanel>
      )
    );
  }

  return (
    <Sheet
      open={isOpen}
      onOpenChange={() => {
        onClose();
      }}
    >
      <SheetContent
        closeLabel={STRINGS.close}
        aria-describedby={undefined}
        className="gap-3 p-4 print:hidden"
        onOpenAutoFocus={(event) => {
          // By default the focus lands on the button for closing.
          event.preventDefault();
          (event.currentTarget as HTMLElement).focus();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();

          // Not if the panel only moved beside the matrix.
          if (!isOpenNow.current) {
            onClosed();
          }
        }}
      >
        <SheetTitle className={`${TITLE} pr-8`}>{title}</SheetTitle>
        {content}
      </SheetContent>
    </Sheet>
  );
};
