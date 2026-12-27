import {
  type SubmitEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { Link, useNavigate } from "react-router";

import {
  buildGrid,
  findSampleProblems,
  type Problems,
  type SamplesDraft,
  SamplesPanel,
  toggleCombination,
  useTakenLabels,
  type ValuesDraft,
  ValuesField,
  valuesField,
} from "@features/sample-grid";
import { readDetails, type Schema } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { useUnsavedInput } from "@shared/lib/unsaved-input";
import { Button } from "@shared/ui/button";
import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";

import { NEW_SAMPLES_STRINGS } from "../config/strings";
import {
  EMPTY_DRAFT,
  isDraftTyped,
  toGridParameters,
  toNewSamples,
} from "../model/draft";
import { readProblems } from "../model/problems";
import { useCreateSamples } from "../model/requests";
import { ValuesPanel } from "./values-panel";

const STRINGS = NEW_SAMPLES_STRINGS;

export const NewSamplesForm = ({
  workspaceId,
  series,
  onReload,
}: {
  workspaceId: string;
  series: Schema<"SeriesSummary">;
  /** Loads the series again after somebody else has changed it. */
  onReload: () => void;
}) => {
  const navigate = useNavigate();
  const form = useRef<HTMLFormElement>(null);
  const submitButton = useRef<HTMLButtonElement>(null);
  const create = useCreateSamples(workspaceId, series.id);
  const seriesPath = workspacePaths(workspaceId).oneSeries(series.id);

  const [draft, setDraft] = useState(EMPTY_DRAFT);
  const { values, samples } = draft;
  const parameters = useMemo(
    () => toGridParameters(series.parameters, values),
    [series.parameters, values],
  );
  const grid = useMemo(
    () => buildGrid({ parameters, samples }),
    [parameters, samples],
  );
  const { takenLabels, isUnchecked, remember } = useTakenLabels(
    workspaceId,
    samples,
    grid,
  );
  const [problems, setProblems] = useState<Problems>(new Map());
  const [refusals, setRefusals] = useState(0);
  const [wasEmpty, setWasEmpty] = useState(false);
  const markSaved = useUnsavedInput(isDraftTyped(draft));

  // Once the errors are drawn. Correcting one field does not move the focus to the next.
  useEffect(() => {
    form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [refusals]);

  const forget = useCallback((corrected: readonly string[]) => {
    setWasEmpty(false);
    setProblems(
      (shown) =>
        new Map([...shown].filter(([field]) => !corrected.includes(field))),
    );
  }, []);

  const changeValues = (id: string, typed: ValuesDraft) => {
    setDraft((shown) => ({
      ...shown,
      values: new Map([...shown.values, [id, typed]]),
    }));
    // A value can be wrong because of another one, and all together can be too many.
    forget(
      parameters.flatMap(({ key }) =>
        Object.values(ValuesField).map((field) => valuesField(key, field)),
      ),
    );
  };

  const changeSamples = (
    part: { samples: SamplesDraft },
    corrected: readonly string[],
  ) => {
    setDraft((shown) => ({ ...shown, ...part }));
    forget(corrected);
  };

  const toggle = useCallback(
    (key: string) => {
      setDraft((shown) => ({
        ...shown,
        samples: toggleCombination(
          {
            parameters: toGridParameters(series.parameters, shown.values),
            samples: shown.samples,
          },
          key,
        ),
      }));
      forget([]);
    },
    [series.parameters, forget],
  );

  const refuse = (found: Problems) => {
    setProblems(found);
    setRefusals((count) => count + 1);
  };

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (create.isPending) {
      return;
    }
    const found = new Map(findSampleProblems({ parameters, samples }));
    const body = toNewSamples(parameters, samples, series.version);

    // The field of the IDs already says which are taken.
    if (found.size > 0 || takenLabels.length > 0 || body === undefined) {
      create.reset();
      setWasEmpty(found.size === 0 && body === undefined);
      refuse(found);

      return;
    }
    setProblems(found);
    // The fields are locked until the answer arrives, and one of them may have the focus.
    submitButton.current?.focus();
    create.mutate(body, {
      onSuccess: () => {
        markSaved();
        void navigate(seriesPath);
      },
      onError: (error) => {
        const refused = remember(error)
          ? new Map<string, string>()
          : readProblems(readDetails(error), parameters, samples);

        if (refused === undefined) {
          return;
        }
        create.reset();
        refuse(refused);
      },
    });
  };

  return (
    <form
      ref={form}
      method="post"
      noValidate
      onSubmit={submit}
      className="flex flex-col gap-4"
    >
      <fieldset disabled={create.isPending} className="contents">
        <ValuesPanel
          parameters={parameters}
          problems={problems}
          onChange={changeValues}
        />
        <SamplesPanel
          parameters={parameters}
          samples={samples}
          grid={grid}
          takenLabels={takenLabels}
          isUnchecked={isUnchecked}
          problems={problems}
          emptyText={STRINGS.noValues}
          onChange={changeSamples}
          onToggle={toggle}
        />
      </fieldset>
      {create.isError && (
        <ChangeFailedAlert
          error={create.error}
          onReload={() => {
            // The pressed button disappears.
            submitButton.current?.focus();
            create.reset();
            onReload();
          }}
        />
      )}
      <div className="flex flex-wrap items-center justify-end gap-2">
        {wasEmpty && (
          <p role="alert" className="m-0 mr-auto text-[13px] text-destructive">
            {STRINGS.nothingToAdd}
          </p>
        )}
        <Button asChild variant="outline">
          <Link to={seriesPath}>{STRINGS.cancel}</Link>
        </Button>
        <Button
          ref={submitButton}
          type="submit"
          aria-disabled={create.isPending}
          className="aria-disabled:opacity-50"
        >
          {create.isPending
            ? STRINGS.submitting
            : grid.sampleCount === 0
              ? STRINGS.submit
              : STRINGS.submitWithCount(grid.sampleCount)}
        </Button>
      </div>
    </form>
  );
};
