import { useId } from "react";

import {
  type GridParameterDraft,
  NO_UNIT,
  type Problems,
  type ValuesDraft,
  ValuesFields,
} from "@features/sample-grid";
import { Panel } from "@shared/ui/layout";

import { NEW_SAMPLES_STRINGS } from "../config/strings";

const STRINGS = NEW_SAMPLES_STRINGS.parameters;

const ParameterValues = ({
  parameter: { key, name, unit, values },
  problems,
  onChange,
}: {
  parameter: GridParameterDraft;
  problems: Problems;
  onChange: (values: ValuesDraft) => void;
}) => {
  const titleId = useId();

  return (
    <div
      role="group"
      aria-labelledby={titleId}
      className="flex flex-col gap-3 border-t py-4 first:border-t-0 last:pb-0"
    >
      <h3
        id={titleId}
        className="m-0 text-sm font-semibold wrap-anywhere text-foreground"
      >
        {unit === NO_UNIT ? name : `${name}, ${unit}`}
      </h3>
      <ValuesFields
        parameterKey={key}
        values={values}
        problems={problems}
        onChange={onChange}
      />
    </div>
  );
};

/** The parameters of the series, which only get values here. */
export const ValuesPanel = ({
  parameters,
  problems,
  onChange,
}: {
  parameters: readonly GridParameterDraft[];
  problems: Problems;
  /** With the ID of the parameter. */
  onChange: (id: string, values: ValuesDraft) => void;
}) => (
  <Panel title={STRINGS.title} subtitle={STRINGS.subtitle}>
    <div className="mt-2">
      {parameters.map((parameter) => (
        <ParameterValues
          key={parameter.key}
          parameter={parameter}
          problems={problems}
          onChange={(values) => {
            onChange(parameter.key, values);
          }}
        />
      ))}
    </div>
  </Panel>
);
