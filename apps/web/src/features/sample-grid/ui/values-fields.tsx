import { useId } from "react";

import { Field } from "@shared/ui/field";
import { ToggleGroup, ToggleGroupItem } from "@shared/ui/toggle-group";

import { SAMPLE_GRID_STRINGS } from "../config/strings";
import {
  readValues,
  type ValuesDraft,
  ValuesField,
  ValuesMode,
} from "../model/parameter-values";
import { type Problems, valuesField } from "../model/sample-problems";

const STRINGS = SAMPLE_GRID_STRINGS.values;

const FIELDS = {
  [ValuesMode.Range]: [ValuesField.From, ValuesField.To, ValuesField.Step],
  [ValuesMode.List]: [ValuesField.List],
};

/** Which values of one parameter the samples get. */
export const ValuesFields = ({
  parameterKey,
  values,
  problems,
  onChange,
}: {
  parameterKey: string;
  values: ValuesDraft;
  problems: Problems;
  onChange: (values: ValuesDraft) => void;
}) => {
  const modeId = useId();
  const count = readValues(values).values.length;

  return (
    <div className="col-span-full grid grid-cols-[minmax(0,1fr)_auto] items-start gap-3 sm:grid-cols-[auto_minmax(0,1fr)_5.5rem]">
      <div className="flex flex-col gap-1.5">
        <span id={modeId} className="text-[13px] font-medium">
          {STRINGS.mode}
        </span>
        <ToggleGroup
          type="single"
          variant="outline"
          size="lg"
          aria-labelledby={modeId}
          value={values.mode}
          onValueChange={(chosen) => {
            const mode = Object.values(ValuesMode).find(
              (one) => one === chosen,
            );

            // Empty when the chosen one is pressed again.
            if (mode !== undefined) {
              onChange({ ...values, mode });
            }
          }}
        >
          {Object.values(ValuesMode).map((mode) => (
            <ToggleGroupItem key={mode} value={mode}>
              {STRINGS.modes[mode]}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      </div>
      <div className="grid auto-cols-fr grid-flow-col items-start gap-3 max-sm:col-span-full max-sm:row-start-2">
        {FIELDS[values.mode].map((field) => {
          const name = valuesField(parameterKey, field);

          return (
            <Field
              key={field}
              label={STRINGS[field]}
              error={problems.get(name)}
              type="text"
              name={name}
              autoComplete="off"
              inputMode={field === ValuesField.List ? "text" : "decimal"}
              className="h-10 bg-background font-mono"
              placeholder={
                field === ValuesField.List ? STRINGS.listPlaceholder : undefined
              }
              value={values[field]}
              onChange={({ target }) => {
                onChange({ ...values, [field]: target.value });
              }}
            />
          );
        })}
      </div>
      {/* On the line of the fields, below the one of their labels. */}
      <span className="mt-6.5 flex min-h-10 items-center text-[13px] whitespace-nowrap text-(--color-zinc-600) max-sm:col-start-2 max-sm:row-start-1">
        {count > 0 && STRINGS.count(count)}
      </span>
    </div>
  );
};
