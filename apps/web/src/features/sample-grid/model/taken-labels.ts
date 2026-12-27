import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { ApiError, ApiErrorCode, apiQuery } from "@shared/api";

import {
  hasOneNumberPlace,
  isPatternTooLong,
  readFirstNumber,
  type SampleGrid,
  type SamplesDraft,
} from "./sample-grid";

const TYPING_PAUSE_MS = 300;

/** The value once it has stayed the same for a moment, so that not every key press is asked about. */
const useSettled = (value: string) => {
  const [settled, setSettled] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSettled(value);
    }, TYPING_PAUSE_MS);

    return () => {
      clearTimeout(timer);
    };
  }, [value]);

  return settled;
};

const takenLabelsQuery = (
  workspaceId: string,
  { labelPattern, firstNumber }: SamplesDraft,
  count: number,
) =>
  apiQuery("/api/workspaces/{workspace_id}/taken-sample-labels", {
    params: {
      path: { workspace_id: workspaceId },
      query: {
        label_pattern: labelPattern.trim(),
        first_number: readFirstNumber(firstNumber) ?? 0,
        count,
      },
    },
  });

const NONE: readonly string[] = [];

/**
 * Which of the new IDs other samples have. Empty as long as this is not known: then the answer to
 * saving says it, and `remember` keeps it.
 */
export const useTakenLabels = (
  workspaceId: string,
  samples: SamplesDraft,
  { sampleCount }: SampleGrid,
) => {
  const queryClient = useQueryClient();
  const query = takenLabelsQuery(workspaceId, samples, sampleCount);
  const wanted = JSON.stringify(query.queryKey);
  const canAsk =
    sampleCount > 0 &&
    hasOneNumberPlace(samples.labelPattern) &&
    !isPatternTooLong(samples.labelPattern) &&
    readFirstNumber(samples.firstNumber) !== undefined;
  const isSettled = useSettled(wanted) === wanted;
  const { data, isError } = useQuery({
    ...query,
    enabled: canAsk && isSettled,
  });

  return {
    takenLabels: canAsk ? (data ?? NONE) : NONE,
    /** The answer failed, for example for an editor of the series who only views the workspace. */
    isUnchecked: canAsk && isError && data === undefined,
    /** False if saving was refused for another reason. */
    remember: (error: Error) => {
      const labels =
        error instanceof ApiError && error.code === ApiErrorCode.LabelsTaken
          ? error.details.flatMap(({ label }) => label ?? [])
          : [];

      if (labels.length === 0) {
        return false;
      }
      // An answer from before would say that they are free.
      void queryClient.cancelQueries({ queryKey: query.queryKey });
      queryClient.setQueryData(query.queryKey, labels);

      return true;
    },
  };
};
