import { CircleAlertIcon, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "./alert";

/** Says that an action failed, and why. The texts come from the code of the error. */
export const FailureAlert = ({
  icon: Icon = CircleAlertIcon,
  variant = "destructive",
  texts,
  action,
}: {
  icon?: LucideIcon;
  variant?: "default" | "warning" | "destructive";
  texts: { title: string; explanation: string };
  action?: ReactNode;
}) => (
  <Alert role="alert" variant={variant}>
    <Icon aria-hidden="true" />
    <AlertTitle>{texts.title}</AlertTitle>
    <AlertDescription>
      <p className="m-0">{texts.explanation}</p>
      {action}
    </AlertDescription>
  </Alert>
);
