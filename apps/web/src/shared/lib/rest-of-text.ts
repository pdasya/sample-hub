const SHOWN_CHARACTERS = 12;

/** A typed text from the wrong place on, for the message about it. The API counts characters, not UTF-16 units. */
export const restOf = (text: string, position: number) => {
  const rest = [...text.trim()].slice(position);

  return rest.length > SHOWN_CHARACTERS
    ? `${rest.slice(0, SHOWN_CHARACTERS).join("")}…`
    : rest.join("");
};
