import { readLanguage } from "@seeband/ui/language";

/** The first one is the default. After adding one, the type check lists the texts it lacks. */
const LANGUAGES = ["en"] as const;

type Language = (typeof LANGUAGES)[number];

/** Read once: choosing another language stores the cookie and reloads the page. */
export const LANGUAGE: Language = readLanguage(
  document.cookie,
  LANGUAGES,
  LANGUAGES[0],
);

/**
 * Picks the texts of the current language. Each further language of a slice is a file next to its
 * `strings.ts`, such as `strings-de.ts`, passed here under its code.
 */
export const localized = <Texts>(
  texts: { en: Texts } & Record<Language, NoInfer<Texts>>,
): Texts => texts[LANGUAGE];
