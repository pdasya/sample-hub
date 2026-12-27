import { PlusIcon } from "lucide-react";
import { useId, useRef, useState } from "react";

import type { Problems } from "@features/sample-grid";
import type { Schema } from "@shared/api";
import { Button } from "@shared/ui/button";
import { Panel } from "@shared/ui/layout";

import { NEW_SERIES_STRINGS } from "../config/strings";
import type { ChangeDraft } from "../model/draft";
import { SeriesField, stepNameField } from "../model/problems";
import {
  addStep,
  changeStep,
  findRequiredSteps,
  isPlanEdited,
  MAX_STEPS,
  moveStep,
  NO_STEPS,
  removeStep,
  startPlan,
  type StepChange,
  type StepDraft,
  type StepPlanDraft,
} from "../model/step-plan";
import { ChoiceField } from "./choice-field";
import { ReplaceStepsQuestion } from "./replace-steps-question";
import { SortableSteps } from "./sortable-steps";
import { StepHeadings, StepRow } from "./step-row";

const STRINGS = NEW_SERIES_STRINGS.steps;

export const StepsPanel = ({
  plan,
  templates,
  stepTypes,
  problems,
  isLocked,
  onChange,
}: {
  plan: StepPlanDraft;
  templates: readonly Schema<"StepTemplateSummary">[];
  stepTypes: readonly Schema<"StepTypeSummary">[];
  problems: Problems;
  /** While the form is being sent. */
  isLocked: boolean;
  onChange: ChangeDraft;
}) => {
  const addLabelId = useId();
  const addedCount = useRef(0);
  const removeButtons = useRef(new Map<string, HTMLButtonElement>());
  const addButtons = useRef<HTMLDivElement>(null);
  const sourceField = useRef<HTMLDivElement>(null);
  const [notice, setNotice] = useState("");
  /** The template that waits for the answer to the question. */
  const [nextSource, setNextSource] = useState<string>();
  const { steps, source } = plan;
  const isFull = steps.length >= MAX_STEPS;

  const nameOf = (step: StepDraft) =>
    step.name.trim() || STRINGS.numbered(steps.indexOf(step) + 1);

  /** The other one of two steps with the same name may be right by now. */
  const repeatedNames = () =>
    steps
      .map(({ key }) => stepNameField(key))
      .filter((field) => problems.get(field) === STRINGS.nameRepeated);

  const start = (next: string) => {
    setNotice("");
    onChange({ stepPlan: startPlan(next, templates) }, [
      SeriesField.StepPlan,
      ...steps.map(({ key }) => stepNameField(key)),
    ]);
  };

  const add = (type: Schema<"StepTypeSummary">) => {
    if (isFull) {
      return;
    }
    addedCount.current += 1;
    const next = addStep(plan, type, `added-${String(addedCount.current)}`);
    setNotice(STRINGS.added(next.steps.at(-1)?.name ?? type.name));
    onChange({ stepPlan: next }, [SeriesField.StepPlan]);
  };

  const change = (key: string, part: StepChange) => {
    onChange(
      { stepPlan: changeStep(plan, key, part) },
      part.name === undefined ? [] : [stepNameField(key), ...repeatedNames()],
    );
  };

  const move = (key: string, place: number) => {
    const step = steps.find((other) => other.key === key);

    if (step === undefined) {
      return;
    }
    setNotice(STRINGS.moved(nameOf(step), place + 1, steps.length));
    onChange({ stepPlan: moveStep(plan, step, place) }, []);
  };

  const remove = (step: StepDraft) => {
    setNotice(STRINGS.removed(nameOf(step)));
    onChange({ stepPlan: removeStep(plan, step) }, [
      stepNameField(step.key),
      ...repeatedNames(),
    ]);
    // While the row is still there, so that the focus is never lost.
    const place = steps.indexOf(step);
    const neighbor = steps[place + 1] ?? steps[place - 1];
    const next =
      neighbor === undefined
        ? addButtons.current?.querySelector("button")
        : removeButtons.current.get(neighbor.key);
    next?.focus();
  };

  return (
    <Panel title={STRINGS.title} subtitle={STRINGS.subtitle}>
      <div ref={sourceField} className="mt-4 mb-5 sm:max-w-xs">
        <ChoiceField
          label={STRINGS.source}
          placeholder={STRINGS.sourcePlaceholder}
          value={source}
          choices={[
            ...templates.map(({ id, name }) => ({ value: id, text: name })),
            { value: NO_STEPS, text: STRINGS.noSteps },
          ]}
          error={problems.get(SeriesField.StepPlan)}
          onChange={(next) => {
            if (isPlanEdited(plan)) {
              setNextSource(next);
            } else {
              start(next);
            }
          }}
        />
      </div>
      <ReplaceStepsQuestion
        isOpen={nextSource !== undefined}
        onKeep={() => {
          setNextSource(undefined);
        }}
        onReplace={() => {
          if (nextSource !== undefined) {
            start(nextSource);
          }
        }}
        restoreFocus={() => {
          sourceField.current?.querySelector("button")?.focus();
        }}
      />
      <div
        role="group"
        aria-label={STRINGS.title}
        // A step dragged below the end would make the page longer, and it would scroll forever.
        className="overflow-y-clip"
      >
        {steps.length === 0 ? (
          <p className="m-0 text-(--color-zinc-600)">{STRINGS.empty}</p>
        ) : (
          <>
            <StepHeadings />
            <SortableSteps
              keys={steps.map(({ key }) => key)}
              isLocked={isLocked}
              onMove={move}
            >
              {steps.map((step, index) => (
                <StepRow
                  key={step.key}
                  number={index + 1}
                  count={steps.length}
                  step={step}
                  type={stepTypes.find(({ id }) => id === step.typeId)}
                  requiredNames={findRequiredSteps(step, plan).map(nameOf)}
                  problems={problems}
                  removeButtonRef={(button) => {
                    const buttons = removeButtons.current;
                    buttons.set(step.key, button);

                    return () => {
                      buttons.delete(step.key);
                    };
                  }}
                  onChange={(part) => {
                    change(step.key, part);
                  }}
                  onMove={(place) => {
                    move(step.key, place);
                  }}
                  onRemove={() => {
                    remove(step);
                  }}
                />
              ))}
            </SortableSteps>
            <p className="mt-2 mb-0 text-xs text-(--color-zinc-600)">
              {STRINGS.optionalExplanation}
            </p>
          </>
        )}
      </div>
      <div
        ref={addButtons}
        role="group"
        aria-labelledby={addLabelId}
        className="mt-5 flex flex-wrap items-center gap-2"
      >
        <span id={addLabelId} className="mr-1 text-[13px] font-medium">
          {STRINGS.add}
        </span>
        {stepTypes.map((type) => (
          <Button
            key={type.id}
            type="button"
            variant="outline"
            size="sm"
            aria-disabled={isFull}
            className="aria-disabled:opacity-50"
            onClick={() => {
              add(type);
            }}
          >
            <PlusIcon aria-hidden="true" />
            {type.name}
          </Button>
        ))}
        {isFull && (
          <span className="text-[13px] text-(--color-zinc-600)">
            {STRINGS.full}
          </span>
        )}
      </div>
      <p role="status" className="sr-only">
        {notice}
      </p>
    </Panel>
  );
};
