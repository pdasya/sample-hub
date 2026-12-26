import { useQueryClient } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { readDetails, type Schema } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { useUnsavedInput } from "@shared/lib/unsaved-input";
import { Button } from "@shared/ui/button";
import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";

import { NEW_SERIES_STRINGS } from "../config/strings";
import {
  type ChangeDraft,
  defaultStepPlan,
  type SeriesDraft,
  toNewSeries,
} from "../model/draft";
import {
  findProblems,
  type Problems,
  readProblems,
  SeriesField,
} from "../model/problems";
import { stepTemplatesQuery, useCreateSeries } from "../model/requests";
import { BasicsPanel } from "./basics-panel";
import { ParametersPanel } from "./parameters-panel";

const STRINGS = NEW_SERIES_STRINGS;

const isDraftTyped = (draft: SeriesDraft, firstStepPlan: string) =>
  draft.name.trim() !== "" ||
  draft.formula.trim() !== "" ||
  draft.stepPlan !== firstStepPlan ||
  draft.parameters.length > 0;

export const NewSeriesForm = ({
  workspace,
  templates,
  quantities,
}: {
  workspace: Schema<"WorkspaceSummary">;
  templates: readonly Schema<"StepTemplateSummary">[];
  quantities: readonly Schema<"QuantitySummary">[];
}) => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const form = useRef<HTMLFormElement>(null);
  const submitButton = useRef<HTMLButtonElement>(null);
  const create = useCreateSeries(workspace.id);
  const seriesPath = workspacePaths(workspace.id).series;

  const [firstStepPlan] = useState(() => defaultStepPlan(templates));
  const [draft, setDraft] = useState<SeriesDraft>({
    name: "",
    formula: "",
    stepPlan: firstStepPlan,
    parameters: [],
  });
  const [problems, setProblems] = useState<Problems>(new Map());
  const [refusals, setRefusals] = useState(0);
  const markSaved = useUnsavedInput(isDraftTyped(draft, firstStepPlan));

  // Once the errors are drawn. Correcting one field does not move the focus to the next.
  useEffect(() => {
    form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [refusals]);

  const change: ChangeDraft = (part, corrected) => {
    setDraft((shown) => ({ ...shown, ...part }));
    setProblems(
      (shown) =>
        new Map([...shown].filter(([field]) => !corrected.includes(field))),
    );
  };

  const refuse = (found: Problems) => {
    setProblems(found);
    setRefusals((count) => count + 1);
  };

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (create.isPending) {
      return;
    }
    const found = findProblems(draft, templates);

    if (found.size > 0) {
      create.reset();
      refuse(found);

      return;
    }
    setProblems(found);
    // The fields are locked until the answer arrives, and one of them may have the focus.
    submitButton.current?.focus();
    create.mutate(toNewSeries(draft), {
      onSuccess: () => {
        markSaved();
        void navigate(seriesPath);
      },
      onError: (error) => {
        const refused = readProblems(readDetails(error), draft);

        if (refused === undefined) {
          return;
        }
        create.reset();
        refuse(refused);

        if (refused.has(SeriesField.StepPlan)) {
          setDraft((shown) => ({ ...shown, stepPlan: "" }));
          void queryClient.invalidateQueries({
            queryKey: stepTemplatesQuery(workspace.id).queryKey,
          });
        }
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
          templates={templates}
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
          {create.isPending ? STRINGS.submitting : STRINGS.submit}
        </Button>
      </div>
    </form>
  );
};
