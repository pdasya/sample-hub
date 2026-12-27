import { expect, test } from "vitest";

import type { Schema } from "@shared/api";

import {
  addStep,
  changeStep,
  moveStep,
  NO_STEPS,
  removeStep,
  startPlan,
  type StepPlanDraft,
  toNewSteps,
} from "./step-plan";

const step = (
  name: string,
  required: string[],
  isExtra = false,
): Schema<"TemplateStepSummary"> => ({
  id: name,
  step_type_id: `type ${name}`,
  name,
  done_on: "crystal",
  is_optional: false,
  is_extra: isExtra,
  required_step_ids: required,
});
const TEMPLATE: Schema<"StepTemplateSummary"> = {
  id: "template",
  name: "Invented template",
  is_default: true,
  steps: [
    step("Synthesis", []),
    step("Annealing", ["Synthesis"]),
    step("S & ρ", ["Annealing"]),
    step("Pressing", ["Synthesis"], true),
    step("Density", ["Pressing"], true),
  ],
  version: 1,
  can_edit: true,
};

const typeOf = (name: string): Schema<"StepTypeSummary"> => ({
  id: `type ${name}`,
  code: null,
  name,
  kind: "measurement",
  result: "file",
  quantity: null,
  unit: null,
  done_on: "sample",
});

const start = () => startPlan(TEMPLATE.id, [TEMPLATE]);
const add = (plan: StepPlanDraft, name: string, key = "new") =>
  addStep(plan, typeOf(name), key);
const remove = (plan: StepPlanDraft, name: string) =>
  removeStep(
    plan,
    plan.steps.find((other) => other.name === name) ?? expect.unreachable(),
  );

/** Each step with the names of those that it waits for. */
const planOf = (plan: StepPlanDraft) => {
  const sent = toNewSteps(plan);

  return sent.map(({ name, required_steps }) => [
    name,
    required_steps.map((place) => sent[place]?.name),
  ]);
};

test("an extra step waits for what is behind the extra step that is missing", () => {
  const plan = add(start(), "Density");
  expect(planOf(plan).at(-1)).toEqual(["Density", ["Synthesis"]]);

  expect(planOf(add(plan, "Pressing")).slice(-2)).toEqual([
    ["Density", ["Pressing"]],
    ["Pressing", ["Synthesis"]],
  ]);
});

test("a removed step comes back as it was, and others wait for it again", () => {
  const removed = remove(start(), "Annealing");
  expect(planOf(removed)).toEqual([
    ["Synthesis", []],
    ["S & ρ", ["Synthesis"]],
  ]);

  expect(planOf(add(removed, "Annealing"))).toEqual([
    ["Synthesis", []],
    ["S & ρ", ["Annealing"]],
    ["Annealing", ["Synthesis"]],
  ]);
});

test("a second step of a type gets a number and waits for nothing", () => {
  const twice = add(start(), "Annealing", "first");
  const plan = add(twice, "Annealing", "second");

  expect(planOf(plan).slice(3)).toEqual([
    ["Annealing 2", []],
    ["Annealing 3", []],
  ]);
  expect(planOf(plan)[2]).toEqual(["S & ρ", ["Annealing"]]);
});

test("of two removed steps the one that others wait for comes back first", () => {
  const twice = add(start(), "Annealing");
  const removed = remove(remove(twice, "Annealing"), "Annealing 2");

  expect(planOf(add(removed, "Annealing")).slice(1)).toEqual([
    ["S & ρ", ["Annealing"]],
    ["Annealing", ["Synthesis"]],
  ]);
});

test("a step that was removed without a name gets the one of its type", () => {
  const unnamed = changeStep(start(), "Annealing", { name: " " });

  expect(planOf(add(remove(unnamed, " "), "Annealing")).at(-1)).toEqual([
    "Annealing",
    ["Synthesis"],
  ]);
});

test("another order changes only the order", () => {
  const plan = start();
  const [first] = plan.steps;
  const moved = moveStep(plan, first ?? expect.unreachable(), 2);

  expect(planOf(moved)).toEqual([
    ["Annealing", ["Synthesis"]],
    ["S & ρ", ["Annealing"]],
    ["Synthesis", []],
  ]);
});

test("without a template a step is as its type says", () => {
  const plan = add(startPlan(NO_STEPS, [TEMPLATE]), "Hall");

  expect(toNewSteps(plan)).toEqual([
    {
      step_type_id: "type Hall",
      name: "Hall",
      done_on: "sample",
      is_optional: false,
      required_steps: [],
    },
  ]);
});
