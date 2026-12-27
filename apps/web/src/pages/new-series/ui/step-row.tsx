import { ArrowDownIcon, ArrowUpIcon, XIcon } from "lucide-react";
import { useId } from "react";

import type { Schema } from "@shared/api";
import { cn } from "@shared/lib/utils";
import { Button } from "@shared/ui/button";
import { FieldError } from "@shared/ui/field";
import { Input } from "@shared/ui/input";
import { Switch } from "@shared/ui/switch";

import { NEW_SERIES_STRINGS } from "../config/strings";
import { type Problems, stepNameField } from "../model/problems";
import type { StepChange, StepDraft } from "../model/step-plan";
import { ChoiceField } from "./choice-field";

const STRINGS = NEW_SERIES_STRINGS.steps;

const COLUMNS =
  "lg:grid-cols-[4.25rem_minmax(0,1.5fr)_7.5rem_minmax(0,0.8fr)_minmax(0,1.2fr)_4rem_2.5rem]";
/** On a wide screen the headings above the columns say the same. */
const LABEL = "text-[13px] font-medium lg:sr-only";

const PLACES = Object.entries(STRINGS.places).map(([value, text]) => ({
  value,
  text,
}));

const isPlace = (value: string): value is Schema<"DoneOn"> =>
  value in STRINGS.places;

const describeResult = ({ result, unit }: Schema<"StepTypeSummary">) =>
  unit === null || unit === "1"
    ? STRINGS.results[result]
    : STRINGS.numberIn(unit);

export const StepHeadings = () => (
  <div
    aria-hidden="true"
    className={cn(
      "hidden gap-3 pb-2 text-[13px] font-medium text-(--color-zinc-600) lg:grid",
      COLUMNS,
    )}
  >
    <span className="col-start-2">{STRINGS.name}</span>
    <span>{STRINGS.doneOn}</span>
    <span>{STRINGS.result}</span>
    <span>{STRINGS.requires}</span>
    <span>{STRINGS.optional}</span>
  </div>
);

const Fact = ({
  id,
  label,
  text,
}: {
  id: string;
  label: string;
  text: string;
}) => (
  <div
    id={id}
    className="flex min-w-0 flex-col gap-1.5 lg:min-h-10 lg:justify-center"
  >
    <span className={LABEL}>{label}</span>
    <span className="text-[13px] wrap-anywhere text-(--color-zinc-600)">
      {text}
    </span>
  </div>
);

export const StepRow = ({
  number,
  isLast,
  step,
  type,
  requiredNames,
  problems,
  removeButtonRef,
  onChange,
  onMove,
  onRemove,
}: {
  number: number;
  isLast: boolean;
  step: StepDraft;
  /** Undefined if the type is newer than the loaded ones. */
  type: Schema<"StepTypeSummary"> | undefined;
  requiredNames: readonly string[];
  problems: Problems;
  removeButtonRef: (button: HTMLButtonElement) => () => void;
  onChange: (part: StepChange) => void;
  /** By this many places. */
  onMove: (distance: -1 | 1) => void;
  onRemove: () => void;
}) => {
  const id = useId();
  const nameError = problems.get(stepNameField(step.key));
  const shownName = step.name.trim() || STRINGS.numbered(number);
  const moves = [
    {
      distance: -1,
      Icon: ArrowUpIcon,
      label: STRINGS.moveUp(shownName),
      isImpossible: number === 1,
    },
    {
      distance: 1,
      Icon: ArrowDownIcon,
      label: STRINGS.moveDown(shownName),
      isImpossible: isLast,
    },
  ] as const;

  return (
    <div
      role="group"
      aria-label={STRINGS.row(number, step.name.trim())}
      aria-describedby={`${id}-result ${id}-requires`}
      className={cn(
        "grid grid-cols-4 items-start gap-3 border-t py-4 lg:py-2",
        COLUMNS,
      )}
    >
      {/* As high as the fields, on a narrow screen below the line of their labels. */}
      <div className="flex h-10 items-center gap-0.5 max-lg:mt-6.5">
        {moves.map(({ distance, Icon, label, isImpossible }) => (
          <Button
            key={distance}
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={label}
            // Not disabled: a step that has reached the end would lose the focus.
            aria-disabled={isImpossible}
            className="aria-disabled:opacity-30"
            onClick={() => {
              if (!isImpossible) {
                onMove(distance);
              }
            }}
          >
            <Icon aria-hidden="true" />
          </Button>
        ))}
      </div>
      <div className="flex min-w-0 flex-col gap-1.5 max-lg:col-span-3">
        <label htmlFor={`${id}-name`} className={LABEL}>
          {STRINGS.name}
        </label>
        <Input
          id={`${id}-name`}
          type="text"
          name={stepNameField(step.key)}
          autoComplete="off"
          className="h-10 bg-background"
          aria-invalid={nameError !== undefined}
          aria-describedby={
            nameError === undefined ? undefined : `${id}-name-error`
          }
          value={step.name}
          onChange={({ target }) => {
            onChange({ name: target.value });
          }}
        />
        {nameError !== undefined && (
          <FieldError id={`${id}-name-error`}>{nameError}</FieldError>
        )}
      </div>
      <div className="max-lg:col-span-2">
        <ChoiceField
          label={STRINGS.doneOn}
          labelClassName="lg:sr-only"
          value={step.doneOn}
          choices={PLACES}
          error={undefined}
          onChange={(place) => {
            if (isPlace(place)) {
              onChange({ doneOn: place });
            }
          }}
        />
      </div>
      <div className="max-lg:col-span-2">
        <Fact
          id={`${id}-result`}
          label={STRINGS.result}
          text={type === undefined ? "" : describeResult(type)}
        />
      </div>
      <div className="max-lg:col-span-2">
        <Fact
          id={`${id}-requires`}
          label={STRINGS.requires}
          text={requiredNames.join(", ") || STRINGS.requiresNothing}
        />
      </div>
      <div className="flex flex-col gap-1.5 lg:h-10 lg:justify-center">
        <label htmlFor={`${id}-optional`} className={LABEL}>
          {STRINGS.optional}
        </label>
        <Switch
          id={`${id}-optional`}
          checked={step.isOptional}
          onCheckedChange={(isOptional) => {
            onChange({ isOptional });
          }}
        />
      </div>
      <Button
        ref={removeButtonRef}
        type="button"
        variant="ghost"
        size="icon"
        aria-label={STRINGS.remove(shownName)}
        className="size-10 max-lg:self-end max-lg:justify-self-end"
        onClick={onRemove}
      >
        <XIcon aria-hidden="true" />
      </Button>
    </div>
  );
};
