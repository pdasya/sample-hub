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
  NO_SAMPLES,
  type Problems,
  SamplesPanel,
  toggleCombination,
  useTakenLabels,
} from "@features/sample-grid";
import { readDetails, type Schema } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { useUnsavedInput } from "@shared/lib/unsaved-input";
import { Button } from "@shared/ui/button";
import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";

import { NEW_SERIES_STRINGS } from "../config/strings";
import {
  type ChangeDraft,
  type SeriesDraft,
  toNewSeries,
} from "../model/draft";
import { findProblems, readProblems } from "../model/problems";
import { useCreateSeries } from "../model/requests";
import { buildGrid, NO_SAMPLES, toggleCombination } from "../model/sample-grid";
import { isPlanEdited, startDefaultPlan } from "../model/step-plan";
import { useTakenLabels } from "../model/taken-labels";
import { BasicsPanel } from "./basics-panel";
import { ParametersPanel } from "./parameters-panel";
import { SamplesPanel } from "./samples-panel";
import { StepsPanel } from "./steps-panel";

const STRINGS = NEW_SERIES_STRINGS;

const isDraftTyped = (draft: SeriesDraft, firstSource: string) =>
  draft.name.trim() !== "" ||
  draft.formula.trim() !== "" ||
  draft.stepPlan.source !== firstSource ||
  isPlanEdited(draft.stepPlan) ||
  draft.parameters.length > 0;

export const NewSeriesForm = ({
  workspace,
  templates,
  quantities,
  stepTypes,
}: {
  workspace: Schema<"WorkspaceSummary">;
  templates: readonly Schema<"StepTemplateSummary">[];
  quantities: readonly Schema<"QuantitySummary">[];
  stepTypes: readonly Schema<"StepTypeSummary">[];
}) => {
  const navigate = useNavigate();
  const form = useRef<HTMLFormElement>(null);
  const submitButton = useRef<HTMLButtonElement>(null);
  const create = useCreateSeries(workspace.id);
  const seriesPath = workspacePaths(workspace.id).series;

  const [firstStepPlan] = useState(() => startDefaultPlan(templates));
  const [draft, setDraft] = useState<SeriesDraft>({
    name: "",
    formula: "",
    stepPlan: firstStepPlan,
    parameters: [],
    samples: NO_SAMPLES,
  });
  const { parameters, samples } = draft;
  const grid = useMemo(
    () => buildGrid({ parameters, samples }),
    [parameters, samples],
  );
  const { takenLabels, remember } = useTakenLabels(workspace.id, samples, grid);
  const [problems, setProblems] = useState<Problems>(new Map());
  const [refusals, setRefusals] = useState(0);
  const markSaved = useUnsavedInput(isDraftTyped(draft, firstStepPlan.source));

  // Once the errors are drawn. Correcting one field does not move the focus to the next.
  useEffect(() => {
    form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [refusals]);

  const change: ChangeDraft = useCallback((part, corrected) => {
    setDraft((shown) => ({ ...shown, ...part }));
    setProblems(
      (shown) =>
        new Map([...shown].filter(([field]) => !corrected.includes(field))),
    );
  }, []);

  const toggle = useCallback((key: string) => {
    setDraft((shown) => ({
      ...shown,
      samples: toggleCombination(shown, key),
    }));
  }, []);

  const refuse = (found: Problems) => {
    setProblems(found);
    setRefusals((count) => count + 1);
  };

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (create.isPending) {
      return;
    }
    const found = findProblems(draft);

    // The field of the IDs already says which are taken.
    if (found.size > 0 || takenLabels.length > 0) {
      create.reset();
      refuse(found);

      return;
    }
    setProblems(found);
    // The fields are locked until the answer arrives, and one of them may have the focus.
    submitButton.current?.focus();
    create.mutate(toNewSeries(draft), {
      onSuccess: ({ id }) => {
        markSaved();
        void navigate(workspacePaths(workspace.id).oneSeries(id));
      },
      onError: (error) => {
        const refused = remember(error)
          ? new Map<string, string>()
          : readProblems(readDetails(error), draft);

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
        <BasicsPanel
          draft={draft}
          isPersonal={workspace.is_personal}
          problems={problems}
          onChange={change}
        />
        <ParametersPanel
          parameters={draft.parameters}
          quantities={quantities}
          problems={problems}
          onChange={change}
        />
        <SamplesPanel
          parameters={parameters}
          samples={samples}
          grid={grid}
          takenLabels={takenLabels}
          problems={problems}
<<<<<<< HEAD
          emptyText={STRINGS.noSamples}
=======
>>>>>>> origin/main
          onChange={change}
          onToggle={toggle}
        />
        <StepsPanel
          plan={draft.stepPlan}
          templates={templates}
          stepTypes={stepTypes}
          problems={problems}
          isLocked={create.isPending}
          onChange={change}
        />
      </fieldset>
      {create.isError && (
        <ChangeFailedAlert error={create.error} onReload={create.reset} />
      )}
      <div className="flex flex-wrap justify-end gap-2">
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
              : STRINGS.submitWithSamples(grid.sampleCount)}
        </Button>
      </div>
    </form>
  );
};
