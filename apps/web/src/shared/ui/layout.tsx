import type { ReactNode, Ref } from "react";

import { SHARED_STRINGS } from "../config";

/** The heading of a screen, which also names the browser tab. One for each page. */
export const PageHeading = ({
  titleRef,
  title,
  subtitle,
  status,
  actions,
}: {
  /** For moving the focus to the title when the page changes under the person. */
  titleRef?: Ref<HTMLHeadingElement> | undefined;
  title: string;
  subtitle?: string;
  status?: ReactNode;
  actions?: ReactNode;
}) => (
  <div className="flex flex-wrap items-end justify-between gap-3">
    <title>{`${title} · ${SHARED_STRINGS.appName}`}</title>
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <h1
          ref={titleRef}
          tabIndex={titleRef === undefined ? undefined : -1}
          className="m-0 text-2xl font-semibold tracking-[-0.02em] outline-none"
        >
          {title}
        </h1>
        {status}
      </div>
      {subtitle !== undefined && (
        <p className="mt-1 mb-0 text-muted-foreground">{subtitle}</p>
      )}
    </div>
    {actions !== undefined && (
      <div className="flex flex-wrap gap-2 print:hidden">{actions}</div>
    )}
  </div>
);

/** A page without the navigation, before it is known which screen the person gets. */
export const BarePage = ({ children }: { children: ReactNode }) => (
  <main className="min-h-dvh bg-(--color-zinc-50) px-4 pt-6 lg:px-8">
    {children}
  </main>
);

export const Panel = ({
  title,
  subtitle,
  action,
  children,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  children?: ReactNode;
}) => (
  <section className="rounded-xl border bg-card shadow-card">
    <div className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="m-0 text-base font-semibold tracking-[-0.01em]">
          {title}
        </h2>
        {action}
      </div>
      {subtitle !== undefined && (
        <p className="mt-1 mb-0 text-[13px] text-muted-foreground">
          {subtitle}
        </p>
      )}
      {children}
    </div>
  </section>
);
