import { type DraggableSyntheticListeners, useDndMonitor } from "@dnd-kit/core";
import { GripVerticalIcon } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@shared/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@shared/ui/dropdown-menu";

import { NEW_SERIES_STRINGS } from "../config/strings";

const STRINGS = NEW_SERIES_STRINGS.steps;

/** Dragged, it moves the step. Pressed, it opens a menu that does the same. */
export const StepHandle = ({
  name,
  place,
  count,
  dragRef,
  dragListeners,
  onMove,
}: {
  name: string;
  /** Counted from 0, among `count` steps. */
  place: number;
  count: number;
  dragRef: (element: HTMLElement | null) => void;
  dragListeners: DraggableSyntheticListeners;
  /** To this place, counted from 0. */
  onMove: (place: number) => void;
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const handle = useRef<HTMLButtonElement>(null);
  useDndMonitor({
    onDragStart: () => {
      setIsOpen(false);
    },
  });
  const last = count - 1;
  const moves = [
    { text: STRINGS.moveUp, target: place - 1, isPossible: place > 0 },
    { text: STRINGS.moveDown, target: place + 1, isPossible: place < last },
    { text: STRINGS.moveToStart, target: 0, isPossible: place > 0 },
    { text: STRINGS.moveToEnd, target: last, isPossible: place < last },
  ];

  return (
    // Not modal, or the announcement of the new place would be hidden from screen readers.
    <DropdownMenu modal={false} open={isOpen} onOpenChange={setIsOpen}>
      <DropdownMenuTrigger asChild>
        <Button
          ref={(button) => {
            handle.current = button;
            dragRef(button);
          }}
          type="button"
          variant="ghost"
          size="icon"
          aria-label={STRINGS.move(name, place + 1, count)}
          // A finger on it drags the step instead of scrolling the page.
          className="h-10 w-8 cursor-grab touch-none text-(--color-zinc-600) active:cursor-grabbing"
          {...dragListeners}
          onPointerDown={(event) => {
            dragListeners?.onPointerDown?.(event);
            // The menu would open at once. It waits for the click, which a drag does not end with.
            event.preventDefault();
          }}
          onClick={() => {
            setIsOpen(!isOpen);
          }}
        >
          <GripVerticalIcon aria-hidden="true" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        onPointerDownOutside={(event) => {
          // The click that follows closes the menu. Closed already now, it would open again.
          if (
            event.target instanceof Node &&
            handle.current?.contains(event.target)
          ) {
            event.preventDefault();
          }
        }}
      >
        {moves.map(({ text, target, isPossible }) => (
          <DropdownMenuItem
            key={text}
            disabled={!isPossible}
            onSelect={() => {
              onMove(target);
            }}
          >
            {text}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
};
