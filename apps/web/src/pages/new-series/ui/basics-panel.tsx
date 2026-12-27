import type { Schema } from "@shared/api";
import { Field } from "@shared/ui/field";
import { Panel } from "@shared/ui/layout";

import { NEW_SERIES_STRINGS } from "../config/strings";
import { type ChangeDraft, NO_STEPS, type SeriesDraft } from "../model/draft";
import { type Problems, SeriesField } from "../model/problems";
import { ChoiceField } from "./choice-field";

const STRINGS = NEW_SERIES_STRINGS.basics;

const describePlan = (
  stepPlan: string,
  templates: readonly Schema<"StepTemplateSummary">[],
) => {
  if (stepPlan === NO_STEPS) {
    return STRINGS.noStepsExplanation;
  }
  const steps = templates.find(({ id }) => id === stepPlan)?.steps ?? [];
  // A new series gets an extra step only if a person adds it.
  const names = steps.filter(({ is_extra }) => !is_extra);

  return names.length === 0
    ? undefined
    : STRINGS.stepsOfPlan(names.map(({ name }) => name));
};

export const BasicsPanel = ({
  draft,
  templates,
  isPersonal,
  problems,
  onChange,
}: {
  draft: SeriesDraft;
  templates: readonly Schema<"StepTemplateSummary">[];
  /** Nobody else can open a personal workspace, so there is no access to explain. */
  isPersonal: boolean;
  problems: Problems;
  onChange: ChangeDraft;
}) => {
  const plan = describePlan(draft.stepPlan, templates);

  return (
    <Panel
      title={STRINGS.title}
      {...(!isPersonal && { subtitle: STRINGS.access })}
    >
      <div className="mt-4 grid items-start gap-4 md:grid-cols-3">
        <Field
          label={STRINGS.name}
          error={problems.get(SeriesField.Name)}
          type="text"
          name="series-name"
          autoComplete="off"
          value={draft.name}
          onChange={({ target }) => {
            onChange({ name: target.value }, [SeriesField.Name]);
          }}
        />
        <Field
          label={STRINGS.formula}
          error={problems.get(SeriesField.Formula)}
          type="text"
          name="series-formula"
          autoComplete="off"
          autoCapitalize="off"
          spellCheck={false}
          className="h-10 bg-background font-mono"
          placeholder={STRINGS.formulaPlaceholder}
          value={draft.formula}
          onChange={({ target }) => {
            onChange({ formula: target.value }, [SeriesField.Formula]);
          }}
        />
        <div className="flex min-w-0 flex-col gap-1.5">
          <ChoiceField
            label={STRINGS.steps}
            placeholder={STRINGS.stepsPlaceholder}
            value={draft.stepPlan}
            choices={[
              ...templates.map(({ id, name }) => ({ value: id, text: name })),
              { value: NO_STEPS, text: STRINGS.noSteps },
            ]}
            error={problems.get(SeriesField.StepPlan)}
            onChange={(stepPlan) => {
              onChange({ stepPlan }, [SeriesField.StepPlan]);
            }}
          />
          {plan !== undefined && (
            <p className="m-0 text-xs text-(--color-zinc-600)">{plan}</p>
          )}
        </div>
      </div>
    </Panel>
  );
};
