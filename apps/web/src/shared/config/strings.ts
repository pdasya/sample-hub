import { localized } from "./language";

/** Text that several slices show. */
export const SHARED_STRINGS = localized({
  en: {
    appName: "Sample Hub",
    goHome: "Go to Home",
    states: {
      loading: "Loading…",
      error: {
        title: "This could not be shown",
        explanation:
          "Try again. If it keeps happening, tell the person who runs Sample Hub what you were doing.",
        retry: "Try again",
      },
      noAccess: {
        title: "You cannot open this",
        explanation:
          "It does not exist, or you have no access to it. If someone sent you the link, ask them to check the link and your access.",
      },
    },
  },
});
