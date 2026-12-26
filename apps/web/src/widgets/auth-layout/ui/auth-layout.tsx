import { CheckIcon } from "lucide-react";
import type { ReactNode } from "react";

import { SHARED_STRINGS } from "@shared/config";
import { AppLogo } from "@shared/ui/app-logo";

import { ABOUT_STRINGS } from "../config/strings";

/** On a narrow screen only the name stays, so that the form is not pushed out of sight. */
const AboutPanel = () => (
  <section
    aria-label={ABOUT_STRINGS.label}
    className="flex flex-col justify-between gap-8 bg-primary px-4 py-3 text-primary-foreground lg:w-2/5 lg:max-w-150 lg:flex-none lg:p-12"
  >
    <div className="flex items-center gap-2.5">
      <AppLogo className="bg-primary-foreground text-primary" />
      <span className="text-base font-semibold">{SHARED_STRINGS.appName}</span>
    </div>
    <div className="hidden max-w-110 flex-col gap-4 lg:flex">
      <p className="m-0 text-[34px] leading-[1.15] font-semibold tracking-[-0.02em]">
        {ABOUT_STRINGS.slogan}
      </p>
      <p className="m-0 text-[15px] text-(--color-zinc-300)">
        {ABOUT_STRINGS.explanation}
      </p>
      <ul className="m-0 flex list-none flex-col gap-2 p-0 text-(--color-zinc-200)">
        {ABOUT_STRINGS.points.map((point) => (
          <li key={point} className="flex items-center gap-2.5">
            <CheckIcon
              aria-hidden="true"
              className="size-4 flex-none text-(--success-border)"
            />
            {point}
          </li>
        ))}
      </ul>
    </div>
    <div className="hidden lg:block" />
  </section>
);

/** The page around a form for people who are not signed in. */
export const AuthLayout = ({ children }: { children: ReactNode }) => (
  <div className="flex min-h-dvh flex-col bg-(--color-zinc-50) lg:flex-row">
    <AboutPanel />
    <main className="flex min-w-0 flex-1 justify-center px-4 py-10 lg:items-center lg:px-6 lg:py-12">
      <div className="flex w-full max-w-100 flex-col gap-5">{children}</div>
    </main>
  </div>
);
