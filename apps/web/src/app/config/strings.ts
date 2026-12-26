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
    roles: { owner: "Owner", editor: "Editor", viewer: "Viewer" },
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
    signOutFailed: "You may still be signed in. Try again.",
  },
});
