import type { Schema } from "@shared/api";

export const MAX_STEPS = 50;

/** The choice of a series without steps. */
export const NO_STEPS = "none";

export interface StepDraft {
  /** Stays the same when the step moves or gets another name. */
  key: string;
  typeId: string;
  name: string;
  doneOn: Schema<"DoneOn">;
  isOptional: boolean;
  /** The steps to be done before this one, also those that the plan does not have. */
  requiredKeys: readonly string[];
}

export type StepChange = Partial<
  Pick<StepDraft, "name" | "doneOn" | "isOptional">
>;

export interface StepPlanDraft {
  /** The ID of the step template it started from, `NO_STEPS`, or empty until it is chosen. */
  source: string;
  /** In the order of the columns, which says nothing about what has to be done first. */
  steps: readonly StepDraft[];
  /** Removed steps and the extra ones of the template. Adding their type brings them back. */
  spare: readonly StepDraft[];
  /** What the plan started with. */
  initialSteps: readonly StepDraft[];
}

export const startPlan = (
  source: string,
  templates: readonly Schema<"StepTemplateSummary">[],
): StepPlanDraft => {
  const templateSteps = templates.find(({ id }) => id === source)?.steps ?? [];
  const take = (isExtra: boolean) =>
    templateSteps
      .filter(({ is_extra }) => is_extra === isExtra)
      .map((step): StepDraft => ({
        key: step.id,
        typeId: step.step_type_id,
        name: step.name,
        doneOn: step.done_on,
        isOptional: step.is_optional,
        requiredKeys: step.required_step_ids,
      }));
  const steps = take(false);

  return { source, steps, spare: take(true), initialSteps: steps };
};

export const startDefaultPlan = (
  templates: readonly Schema<"StepTemplateSummary">[],
) =>
  startPlan(
    templates.length === 0
      ? NO_STEPS
      : (templates.find(({ is_default }) => is_default)?.id ?? ""),
    templates,
  );

/** Whether starting from another template would lose something. */
export const isPlanEdited = ({ steps, initialSteps }: StepPlanDraft) =>
  JSON.stringify(steps) !== JSON.stringify(initialSteps);

/**
 * The steps of the plan to be done before `step`. Behind one that the plan does not have, what
 * that one requires counts instead, as behind a hidden step in the API.
 */
export const findRequiredSteps = (
  step: StepDraft,
  { steps, spare }: StepPlanDraft,
): StepDraft[] => {
  const missing = new Map(spare.map((other) => [other.key, other]));
  const found = new Set<string>();
  const seen = new Set<string>();

  const visit = (keys: readonly string[]) => {
    for (const key of keys) {
      if (seen.has(key)) {
        continue;
      }
      seen.add(key);
      const behind = missing.get(key);

      if (behind === undefined) {
        found.add(key);
      } else {
        visit(behind.requiredKeys);
      }
    }
  };
  visit(step.requiredKeys);

  return steps.filter(({ key }) => found.has(key));
};

const normalized = (name: string) => name.trim().toLowerCase();

/** `name`, with a number if another step has it, such as "XRD 2". */
const freeName = (name: string, steps: readonly StepDraft[]) => {
  const taken = new Set(steps.map((step) => normalized(step.name)));
  let candidate = name;

  for (let number = 2; taken.has(normalized(candidate)); number += 1) {
    candidate = `${name} ${String(number)}`;
  }

  return candidate;
};

/** At the end. `key` is for a step that the plan has not had yet. */
export const addStep = (
  plan: StepPlanDraft,
  type: Schema<"StepTypeSummary">,
  key: string,
): StepPlanDraft => {
  const sameType = plan.spare.filter(({ typeId }) => typeId === type.id);
  const required = new Set(
    plan.steps.flatMap(({ requiredKeys }) => requiredKeys),
  );
  // First the one that other steps wait for.
  const spare =
    sameType.find((step) => required.has(step.key)) ?? sameType.at(0);
  const added: StepDraft = spare ?? {
    key,
    typeId: type.id,
    name: type.name,
    doneOn: type.done_on,
    isOptional: false,
    requiredKeys: [],
  };

  return {
    ...plan,
    steps: [
      ...plan.steps,
      { ...added, name: freeName(added.name.trim() || type.name, plan.steps) },
    ],
    spare: plan.spare.filter((step) => step !== added),
  };
};

export const removeStep = (
  plan: StepPlanDraft,
  removed: StepDraft,
): StepPlanDraft => ({
  ...plan,
  steps: plan.steps.filter((step) => step !== removed),
  spare: [removed, ...plan.spare],
});

export const changeStep = (
  plan: StepPlanDraft,
  key: string,
  part: StepChange,
): StepPlanDraft => ({
  ...plan,
  steps: plan.steps.map((step) =>
    step.key === key ? { ...step, ...part } : step,
  ),
});

/** Changes only the order. `place` is counted from 0. */
export const moveStep = (
  plan: StepPlanDraft,
  moved: StepDraft,
  place: number,
): StepPlanDraft => {
  const steps = plan.steps.filter((step) => step !== moved);
  steps.splice(place, 0, moved);

  return { ...plan, steps };
};

/** The keys of the steps that have the name of an earlier one, whatever the letter case. */
export const findRepeatedNames = (steps: readonly StepDraft[]) => {
  const names = new Set<string>();

  return steps
    .filter(({ name }) => {
      const isRepeated = names.has(normalized(name));
      names.add(normalized(name));

      return isRepeated;
    })
    .map(({ key }) => key);
};

export const toNewSteps = (plan: StepPlanDraft): Schema<"NewStep">[] => {
  const places = new Map(plan.steps.map(({ key }, place) => [key, place]));

  return plan.steps.map((step) => ({
    step_type_id: step.typeId,
    name: step.name.trim(),
    done_on: step.doneOn,
    is_optional: step.isOptional,
    required_steps: findRequiredSteps(step, plan)
      .map(({ key }) => places.get(key))
      .filter((place) => place !== undefined),
  }));
};
