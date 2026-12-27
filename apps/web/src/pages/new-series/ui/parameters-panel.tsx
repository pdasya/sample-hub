import { PlusIcon } from "lucide-react";
import { useRef } from "react";

import {
  NO_VALUES,
  type Problems,
  ValuesField,
  valuesField,
} from "@features/sample-grid";
import type { Schema } from "@shared/api";
import { Button } from "@shared/ui/button";
import { Panel } from "@shared/ui/layout";

import { NEW_SERIES_STRINGS } from "../config/strings";
import {
  type ChangeDraft,
  MAX_PARAMETERS,
  type ParameterChange,
  type ParameterDraft,
} from "../model/draft";
<<<<<<< HEAD
import { ParameterField, parameterField } from "../model/problems";
=======
import { NO_VALUES, ValuesField } from "../model/parameter-values";
import {
  ParameterField,
  parameterField,
  type Problems,
  valuesField,
} from "../model/problems";
>>>>>>> origin/main
import { ParameterRow } from "./parameter-row";

const STRINGS = NEW_SERIES_STRINGS.parameters;

export const ParametersPanel = ({
  parameters,
  quantities,
  problems,
  onChange,
}: {
  parameters: readonly ParameterDraft[];
  quantities: readonly Schema<"QuantitySummary">[];
  problems: Problems;
  onChange: ChangeDraft;
}) => {
  const addedCount = useRef(0);
  const addButton = useRef<HTMLButtonElement>(null);
  const isFull = parameters.length >= MAX_PARAMETERS;

  const add = () => {
    if (isFull) {
      return;
    }
    addedCount.current += 1;
    onChange(
      {
        parameters: [
          ...parameters,
          {
            key: String(addedCount.current),
            name: "",
            quantity: "",
            unit: "",
            values: NO_VALUES,
          },
        ],
      },
      [],
    );
  };

  /** The other one of two parameters with the same name may be right by now. */
  const repeatedNames = () =>
    parameters
      .map(({ key }) => parameterField(key, ParameterField.Name))
      .filter((field) => problems.get(field) === STRINGS.nameRepeated);

  /** A value can be wrong because of another one, and all together can be too many. */
  const allValues = () =>
    parameters.flatMap(({ key }) =>
      Object.values(ValuesField).map((field) => valuesField(key, field)),
    );

  const replace = (key: string, part: ParameterChange) => {
    onChange(
      {
        parameters: parameters.map((parameter) =>
          parameter.key === key ? { ...parameter, ...part } : parameter,
        ),
      },
      [
        ...Object.values(ParameterField)
          .filter((field) => part[field] !== undefined)
          .map((field) => parameterField(key, field)),
        ...(part.name === undefined ? [] : repeatedNames()),
        ...(part.values === undefined ? [] : allValues()),
      ],
    );
  };

  const remove = (key: string) => {
    onChange(
      { parameters: parameters.filter((parameter) => parameter.key !== key) },
      [
        ...Object.values(ParameterField).map((field) =>
          parameterField(key, field),
        ),
        ...repeatedNames(),
        ...allValues(),
      ],
    );
    addButton.current?.focus();
  };

  return (
    <Panel title={STRINGS.title} subtitle={STRINGS.subtitle}>
      {parameters.length === 0 ? (
        <p className="my-4 text-(--color-zinc-600)">{STRINGS.empty}</p>
      ) : (
        <div className="mt-2">
          {parameters.map((parameter, index) => (
            <ParameterRow
              key={parameter.key}
              number={index + 1}
              parameter={parameter}
              quantities={quantities}
              problems={problems}
              onChange={(part) => {
                replace(parameter.key, part);
              }}
              onRemove={() => {
                remove(parameter.key);
              }}
            />
          ))}
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Button
          ref={addButton}
          type="button"
          variant="outline"
          aria-disabled={isFull}
          className="aria-disabled:opacity-50"
          onClick={add}
        >
          <PlusIcon aria-hidden="true" />
          {STRINGS.add}
        </Button>
        {isFull && (
          <span className="text-[13px] text-(--color-zinc-600)">
            {STRINGS.full}
          </span>
        )}
      </div>
    </Panel>
  );
};
