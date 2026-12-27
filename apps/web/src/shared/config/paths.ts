/** The addresses of the screens, so that a page can link to another one without importing it. */
export const PATHS = {
  /** Leads on to the personal workspace. */
  home: "/",
  signIn: "/sign-in",
  signUp: "/sign-up",
  /** Another service sends the browser here. Google knows this address letter by letter. */
  externalAnswer: "/sign-in/:provider",
  finishExternalSignIn: "/sign-in/finish",
  resetPassword: "/reset-password",
  /** The API writes this address into the email. */
  invitation: "/invitations/:invitationId",
} as const;

/**
 * The addresses inside one workspace, so that a link opens the same workspace for a colleague. With
 * `:workspaceId` they are the patterns of the routes.
 */
export const workspacePaths = <Id extends string>(workspaceId: Id) => {
  const home = `/workspaces/${workspaceId}` as const;

  return {
    home,
    series: `${home}/series`,
    newSeries: `${home}/series/new`,
    oneSeries: <SeriesId extends string>(seriesId: SeriesId) =>
      `${home}/series/${seriesId}` as const,
    newSamples: <SeriesId extends string>(seriesId: SeriesId) =>
      `${home}/series/${seriesId}/samples/new` as const,
    members: `${home}/members`,
    samples: `${home}/samples`,
    compare: `${home}/compare`,
    modules: `${home}/modules`,
  } as const;
};
