export const CODE_LENGTH = 6;

export const readDigits = (text: string) =>
  text.replace(/\D/g, "").slice(0, CODE_LENGTH);

/** The new value after typing or autofill. A character that is not a digit changes nothing. */
export const readTypedCode = (typed: string, previous: string) => {
  const digits = readDigits(typed);
  const isRefused = /\D/.test(typed) && digits.length <= previous.length;

  return isRefused ? previous : digits;
};
