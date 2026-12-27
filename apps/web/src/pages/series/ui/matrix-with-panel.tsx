import { useCallback, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { useParams } from "react-router";

import type { Schema } from "@shared/api";

import { CellPanel } from "./cell-panel";
import type { ChosenCell } from "./chosen-cell";
import { MatrixTable } from "./matrix-table";

/** Room for the outline of the chosen cell, in pixels. */
const CELL_MARGIN = 8;

export const MatrixWithPanel = ({
  matrix,
}: {
  matrix: Schema<"SeriesMatrix">;
}) => {
  const { workspaceId = "" } = useParams();
  // Stays when the panel closes, so that the cell is still marked.
  const [chosen, setChosen] = useState<ChosenCell | null>(null);
  const [isOpen, setIsOpen] = useState(false);
  const frame = useRef<HTMLDivElement>(null);
  // How the table was scrolled to keep the chosen cell in sight beside the panel.
  const shift = useRef<{ from: number; to: number }>(null);

  const choose = useCallback((cell: ChosenCell, button: HTMLButtonElement) => {
    const widthBefore = frame.current?.clientWidth ?? 0;
    // At once, because the place of the cell is measured below.
    flushSync(() => {
      setChosen(cell);
      setIsOpen(true);
    });

    if (frame.current === null || frame.current.clientWidth >= widthBefore) {
      return;
    }
    const hidden =
      button.getBoundingClientRect().right +
      CELL_MARGIN -
      frame.current.getBoundingClientRect().right;

    if (hidden > 0) {
      const from = frame.current.scrollLeft;
      frame.current.scrollLeft += hidden;
      shift.current = { from, to: frame.current.scrollLeft };
    }
  }, []);

  const focusCell = () => {
    // Found by its mark, because loading the matrix again can remove the button that was clicked.
    frame.current
      ?.querySelector<HTMLButtonElement>("button[aria-current]")
      ?.focus({ preventScroll: true });
  };

  const close = () => {
    const scrolledTo = frame.current?.scrollLeft;
    flushSync(() => {
      setIsOpen(false);
    });

    // Not if the person has scrolled the table since.
    if (frame.current !== null && shift.current?.to === scrolledTo) {
      frame.current.scrollLeft = shift.current?.from ?? 0;
    }
    shift.current = null;
    focusCell();
  };

  return (
    <div className="flex items-start gap-4">
      <MatrixTable
        matrix={matrix}
        frame={frame}
        chosen={chosen}
        onChoose={choose}
      />
      {chosen !== null && (
        <CellPanel
          workspaceId={workspaceId}
          matrix={matrix}
          cell={chosen}
          isOpen={isOpen}
          onClose={close}
          onClosed={focusCell}
        />
      )}
    </div>
  );
};
