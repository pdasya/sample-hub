import { type SubmitEvent, useId, useRef, useState } from "react";

import { ApiErrorCode, hasCode, type Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { looksLikeEmail } from "@shared/lib/email";
import { useUnsavedInput } from "@shared/lib/unsaved-input";
import { Button } from "@shared/ui/button";
import { DialogClose, DialogFooter } from "@shared/ui/dialog";
import { Field } from "@shared/ui/field";
import { RadioGroup, RadioGroupItem } from "@shared/ui/radio-group";
import { RoleIcon } from "@shared/ui/role-icon";

import { ROLES } from "../config/roles";
import { MEMBERS_STRINGS } from "../config/strings";
import type { useInvite } from "../model/changes";
import { ChangeFailed } from "./change-failed";

const STRINGS = MEMBERS_STRINGS.invite;

type Role = Schema<"Role">;

const DEFAULT_ROLE: Role = "viewer";

const RoleChoice = ({
  role,
  onChange,
}: {
  role: Role;
  onChange: (role: Role) => void;
}) => {
  const id = useId();

  return (
    <div className="flex flex-col gap-2">
      <span id={id} className="text-[13px] font-medium">
        {STRINGS.role}
      </span>
      <RadioGroup
        aria-labelledby={id}
        value={role}
        onValueChange={(value) => {
          onChange(value as Role);
        }}
      >
        {ROLES.map((value) => (
          <div key={value} className="flex gap-2.5">
            <RadioGroupItem
              id={`${id}-${value}`}
              value={value}
              aria-describedby={`${id}-${value}-access`}
              className="mt-0.5"
            />
            <div>
              <label
                htmlFor={`${id}-${value}`}
                className="flex items-center gap-1.5 font-medium"
              >
                <RoleIcon role={value} />
                {SHARED_STRINGS.roles[value]}
              </label>
              <p
                id={`${id}-${value}-access`}
                className="m-0 text-[13px] text-(--color-zinc-600)"
              >
                {MEMBERS_STRINGS.roleAccess[value]}
              </p>
            </div>
          </div>
        ))}
      </RadioGroup>
    </div>
  );
};

export const InviteForm = ({
  invite,
  onInvited,
}: {
  invite: ReturnType<typeof useInvite>;
  onInvited: (email: string) => void;
}) => {
  const email = useRef<HTMLInputElement>(null);
  const [isInvalid, setIsInvalid] = useState(false);
  const [role, setRole] = useState<Role>(DEFAULT_ROLE);
  const [isTyped, setIsTyped] = useState(false);
  useUnsavedInput(isTyped || role !== DEFAULT_ROLE);

  const isMember = hasCode(invite.error, ApiErrorCode.AlreadyMember);
  const isRefused = hasCode(invite.error, ApiErrorCode.ValidationError);

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (invite.isPending) {
      return;
    }
    const address = email.current?.value.trim() ?? "";
    const isValid = looksLikeEmail(address);
    setIsInvalid(!isValid);

    if (!isValid) {
      invite.reset();
      email.current?.focus();

      return;
    }
    invite.mutate(
      { email: address, role },
      {
        onSuccess: () => {
          onInvited(address);
        },
        onError: (error) => {
          if (
            hasCode(error, ApiErrorCode.AlreadyMember) ||
            hasCode(error, ApiErrorCode.ValidationError)
          ) {
            email.current?.focus();
          }
        },
      },
    );
  };

  const emailError = () => {
    if (isInvalid || isRefused) {
      return SHARED_STRINGS.emailInvalid;
    }

    return isMember ? STRINGS.alreadyMember.explanation : undefined;
  };

  return (
    <form
      method="post"
      noValidate
      onSubmit={submit}
      className="flex flex-col gap-4"
    >
      {!isMember && !isRefused && (
        <ChangeFailed error={invite.error} onReload={invite.reset} />
      )}
      <Field
        ref={email}
        label={STRINGS.email}
        error={emailError()}
        type="email"
        name="invited-email"
        autoComplete="off"
        placeholder={SHARED_STRINGS.emailPlaceholder}
        onChange={({ target }) => {
          setIsTyped(target.value.trim() !== "");

          if (looksLikeEmail(target.value.trim())) {
            setIsInvalid(false);
          }

          if (isMember || isRefused) {
            invite.reset();
          }
        }}
      />
      <RoleChoice role={role} onChange={setRole} />
      <DialogFooter>
        <DialogClose asChild>
          <Button
            variant="outline"
            aria-disabled={invite.isPending}
            className="aria-disabled:opacity-50"
          >
            {MEMBERS_STRINGS.cancel}
          </Button>
        </DialogClose>
        <Button
          type="submit"
          aria-disabled={invite.isPending}
          className="aria-disabled:opacity-50"
        >
          {invite.isPending ? STRINGS.submitting : STRINGS.submit}
        </Button>
      </DialogFooter>
    </form>
  );
};
