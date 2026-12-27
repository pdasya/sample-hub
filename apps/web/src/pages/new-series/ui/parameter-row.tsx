import { XIcon } from "lucide-react";
import { useId } from "react";

import { NO_UNIT, type Problems, ValuesFields } from "@features/sample-grid";
import type { Schema } from "@shared/api";
import { Button } from "@shared/ui/button";
import { Field } from "@shared/ui/field";

import { NEW_SERIES_STRINGS } from "../config/strings";
<<<<<<< HEAD
import type { ParameterChange, ParameterDraft } from "../model/draft";
import { ParameterField, parameterField } from "../model/problems";
=======
import {
  NO_UNIT,
  type ParameterChange,
  type ParameterDraft,
} from "../model/draft";
import {
  ParameterField,
  parameterField,
  type Problems,
} from "../model/problems";
>>>>>>> origin/main
import { ChoiceField } from "./choice-field";
import { ValuesFields } from "./values-fields";

const STRINGS = NEW_SERIES_STRINGS.parameters;

export const ParameterRow = ({
  number,
  parameter,
  quantities,
  problems,
  onChange,
  onRemove,
}: {
  number: number;
  parameter: ParameterDraft;
  quantities: readonly Schema<"QuantitySummary">[];
  problems: Problems;
  onChange: (part: ParameterChange) => void;
  onRemove: () => void;
}) => {
  const titleId = useId();
  const quantity = quantities.find(({ code }) => code === parameter.quantity);
  const problemOf = (field: ParameterField) =>
    problems.get(parameterField(parameter.key, field));

  return (
    <div
      role="group"
      aria-labelledby={titleId}
      className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-3 border-t py-4 first:border-t-0 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,1.2fr)_minmax(0,1fr)_auto]"
    >
      <span id={titleId} className="sr-only">
        {STRINGS.numbered(number)}
      </span>
      <Field
        // The person has just added it.
        autoFocus
        label={STRINGS.name}
        error={problemOf(ParameterField.Name)}
        type="text"
        name={parameterField(parameter.key, ParameterField.Name)}
        autoComplete="off"
        value={parameter.name}
        onChange={({ target }) => {
          onChange({ name: target.value });
        }}
      />
      <div className="contents max-sm:col-span-2 max-sm:row-start-2 max-sm:grid max-sm:grid-cols-2 max-sm:gap-3">
        <ChoiceField
          label={STRINGS.quantity}
          placeholder={STRINGS.quantityPlaceholder}
          value={parameter.quantity}
          choices={quantities.map(({ code, name }) => ({
            value: code,
            text: name,
          }))}
          error={problemOf(ParameterField.Quantity)}
          onChange={(code) => {
            onChange({
              quantity: code,
              unit:
                quantities.find((other) => other.code === code)?.default_unit ??
                "",
            });
          }}
        />
        <ChoiceField
          label={STRINGS.unit}
          value={parameter.unit}
          choices={(quantity?.units ?? []).map((unit) => ({
            value: unit,
            text: unit === NO_UNIT ? STRINGS.noUnit : unit,
          }))}
          error={problemOf(ParameterField.Unit)}
          isDisabled={quantity === undefined}
          onChange={(unit) => {
            onChange({ unit });
          }}
        />
      </div>
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label={
          parameter.name.trim() === ""
            ? STRINGS.removeNumbered(number)
            : STRINGS.remove(parameter.name.trim())
        }
        // As high as the fields, below the line of their labels.
        className="mt-6.5 size-10 max-sm:col-start-2 max-sm:row-start-1"
        onClick={onRemove}
      >
        <XIcon aria-hidden="true" />
      </Button>
      <ValuesFields
        parameterKey={parameter.key}
        values={parameter.values}
        problems={problems}
        onChange={(values) => {
          onChange({ values });
        }}
      />
    </div>
  );
};
