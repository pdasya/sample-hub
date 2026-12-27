/** A decimal number without rounding: 0.1 + 0.2 is 0.3 here. Its value is `digits` / 10^`places`. */
interface Decimal {
  digits: bigint;
  places: number;
}

const MAX_LENGTH = 50;

/** As the API takes a value: a point, and a hyphen for the minus sign of a copied text. */
export const normalizeNumber = (text: string) =>
  text.trim().replace("\u2212", "-").replace(/^\+/, "");

/** Undefined for a text that is not a plain decimal number. */
export const readDecimal = (text: string): Decimal | undefined => {
  const number = normalizeNumber(text);

  if (number.length > MAX_LENGTH || !/^-?\d+(\.\d+)?$/.test(number)) {
    return undefined;
  }
  const [whole = "", fraction = ""] = number.split(".");

  return { digits: BigInt(whole + fraction), places: fraction.length };
};

const digitsAt = ({ digits, places }: Decimal, wanted: number) =>
  digits * 10n ** BigInt(wanted - places);

const write = (digits: bigint, places: number) => {
  const text = (digits < 0n ? -digits : digits)
    .toString()
    .padStart(places + 1, "0");
  const whole = text.slice(0, text.length - places);

  return `${digits < 0n ? "-" : ""}${whole}${places > 0 ? `.${text.slice(-places)}` : ""}`;
};

/** The same text for 0.1 and 0.10. */
export const canonical = ({ digits, places }: Decimal) => {
  const text = write(digits, places);

  return places > 0 ? text.replace(/\.?0+$/, "") : text;
};

/** Below 0, 0 or above 0, as for sorting. */
export const compare = (one: Decimal, other: Decimal) => {
  const places = Math.max(one.places, other.places);
  const difference = digitsAt(one, places) - digitsAt(other, places);

  return difference === 0n ? 0 : difference < 0n ? -1 : 1;
};

/**
 * The values from `from` up to `to`, all with the decimal places of the more exact one of `from`
 * and `step`. `step` is above 0. Undefined if there are more than `limit`.
 */
export const listRange = (
  from: Decimal,
  to: Decimal,
  step: Decimal,
  limit: number,
): string[] | undefined => {
  const places = Math.max(from.places, to.places, step.places);
  const shown = Math.max(from.places, step.places);
  const first = digitsAt(from, places);
  const distance = digitsAt(step, places);
  const count = (digitsAt(to, places) - first) / distance + 1n;

  if (count > BigInt(limit)) {
    return undefined;
  }
  const scale = 10n ** BigInt(places - shown);

  return Array.from({ length: Number(count) }, (_, index) =>
    write((first + BigInt(index) * distance) / scale, shown),
  );
};
