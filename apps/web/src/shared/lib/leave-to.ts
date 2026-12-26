/** Opens a page of another site in this tab. */
export const leaveTo = (url: string) => {
  globalThis.location.assign(url);
};
