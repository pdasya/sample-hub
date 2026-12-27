import { SHARED_STRINGS } from "@shared/config";
import { Panel } from "@shared/ui/layout";
import { RoleIcon } from "@shared/ui/role-icon";

import { ROLES } from "../config/roles";
import { MEMBERS_STRINGS } from "../config/strings";

export const RolesPanel = () => (
  <Panel title={MEMBERS_STRINGS.roles}>
    <dl className="m-0 mt-2 flex flex-col gap-2">
      {ROLES.map((role) => (
        <div key={role}>
          <dt className="flex items-center gap-1.5 font-medium">
            <RoleIcon role={role} />
            {SHARED_STRINGS.roles[role]}
          </dt>
          <dd className="m-0 text-(--color-zinc-600)">
            {MEMBERS_STRINGS.roleAccess[role]}
          </dd>
        </div>
      ))}
    </dl>
  </Panel>
);
