import {
  closestCenter,
  DndContext,
  type DragEndEvent,
  type Modifier,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  SortableContext,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import type { ReactNode } from "react";

/** So that a click with a trembling hand is not a drag. */
const DRAG_DISTANCE_PX = 5;

const onlyVertically: Modifier = ({ transform }) => ({ ...transform, x: 0 });

const announceNothing = () => undefined;

/** The panel announces the new place itself, and the keyboard has the menu of the handle. */
const ACCESSIBILITY = {
  announcements: {
    onDragStart: announceNothing,
    onDragOver: announceNothing,
    onDragEnd: announceNothing,
    onDragCancel: announceNothing,
  },
  screenReaderInstructions: { draggable: "" },
};

/** Rows that call `useSortable()` with one of the `keys`. */
export const SortableSteps = ({
  keys,
  isLocked,
  onMove,
  children,
}: {
  keys: string[];
  /** While the form is being sent, a drag that has already begun moves nothing. */
  isLocked: boolean;
  /** The place is the new one, counted from 0. */
  onMove: (key: string, place: number) => void;
  children: ReactNode;
}) => {
  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: DRAG_DISTANCE_PX },
    }),
  );

  const finish = ({ active, over }: DragEndEvent) => {
    if (!isLocked && over !== null && over.id !== active.id) {
      onMove(String(active.id), keys.indexOf(String(over.id)));
    }
  };

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      modifiers={[onlyVertically]}
      accessibility={ACCESSIBILITY}
      onDragEnd={finish}
    >
      <SortableContext items={keys} strategy={verticalListSortingStrategy}>
        {children}
      </SortableContext>
    </DndContext>
  );
};
