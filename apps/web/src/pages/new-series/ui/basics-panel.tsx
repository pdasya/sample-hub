import type { Problems } from "@features/sample-grid";
import { Field } from "@shared/ui/field";
import { Panel } from "@shared/ui/layout";

import { NEW_SERIES_STRINGS } from "../config/strings";
import type { ChangeDraft, SeriesDraft } from "../model/draft";
import { SeriesField } from "../model/problems";

const STRINGS = NEW_SERIES_STRINGS.basics;

export const BasicsPanel = ({
  draft,
  isPersonal,
  problems,
  onChange,
}: {
  draft: SeriesDraft;
  /** Nobody else can open a personal workspace, so there is no access to explain. */
  isPersonal: boolean;
  problems: Problems;
  onChange: ChangeDraft;
}) => {
  return (
    <Panel
      title={STRINGS.title}
      {...(!isPersonal && { subtitle: STRINGS.access })}
    >
      <div className="mt-4 grid items-start gap-4 md:grid-cols-2">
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
      </div>
    </Panel>
  );
};
