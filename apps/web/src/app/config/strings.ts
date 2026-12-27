import { localized } from "@shared/config";

export const APP_STRINGS = localized({
  en: {
    skipToContent: "Skip to content",
    menu: "Menu",
    closeMenu: "Close menu",
    inThisSpace: "In this space",
    space: "Space",
    chooseSpace: "Choose a space",
    personalSpace: { name: "Personal", access: "Only you" },
    newSpace: {
      title: "New space",
      explanation:
        "A shared space for your group or a project. You will be its owner.",
      name: "Name",
      namePlaceholder: "Crystal growth group",
      nameMissing: "Enter a name",
      nameInvalid: "Use one line with up to 200 characters",
      submit: "Create space",
      submitting: "Creating…",
      cancel: "Cancel",
      close: "Close",
    },
    screens: {
      home: "Home",
      series: "Series",
      members: "Members & access",
      samples: "Samples",
      compare: "Compare",
    },
    modules: "Modules",
    moduleNames: {
      seeband: "SeeBand",
      thermal: "Thermal",
      xrd: "XRD",
      microscopy: "Microscopy",
    },
    planned: "Planned",
    signOut: "Sign out",
    signingOut: "Signing out…",
    unsaved: {
      leave: {
        title: "Leave without saving?",
        explanation:
          "What you typed here will be lost, unless it is being saved right now.",
        confirm: "Leave",
      },
      signOut: {
        title: "Sign out without saving?",
        explanation:
          "What you typed here will be lost, unless it is being saved right now.",
        confirm: "Sign out",
      },
      stay: "Stay here",
    },
    signedOut: {
      title: "You are signed out",
      explanation:
        "What you typed is still here, but not saved. Sign in in a new tab with the same account, then come back to this one.",
      signIn: "Sign in in a new tab",
      discard: "Discard it and sign in here",
    },
    signOutFailed: "You may still be signed in. Try again.",
  },
});
