import { createContext } from "react";

export interface ChosenCell {
  sampleId: string;
  stepId: string;
}

/**
 * The ID of the chosen step in one row of the matrix, null in all other rows. A context for each
 * row, so that choosing a cell draws two rows again and not ten thousand cells.
 */
export const ChosenStepContext = createContext<string | null>(null);
