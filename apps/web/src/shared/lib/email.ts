/** Catches slips. Which addresses are accepted is decided by the API. */
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const looksLikeEmail = (text: string) => EMAIL_PATTERN.test(text);
