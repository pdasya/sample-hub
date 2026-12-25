import {
  ChartColumn,
  FlaskConical,
  House,
  type LucideIcon,
  TextAlignStart,
  Users,
} from "lucide-react";

import { PATHS } from "@/shared/config";

import { type APP_STRINGS } from "../config/strings";

interface ScreenLink {
  id: keyof typeof APP_STRINGS.screens;
  path: string;
  icon: LucideIcon;
}

interface ModuleLink {
  id: keyof typeof APP_STRINGS.moduleNames;
  path: string;
  /** The path of the icon, on a 24 × 24 grid. */
  icon: string;
  colorClass: string;
}

export const SCREEN_LINKS: readonly ScreenLink[] = [
  { id: "home", path: PATHS.home, icon: House },
  { id: "series", path: PATHS.series, icon: TextAlignStart },
  { id: "members", path: PATHS.members, icon: Users },
  { id: "samples", path: PATHS.samples, icon: FlaskConical },
  { id: "compare", path: PATHS.compare, icon: ChartColumn },
];

export const MODULE_LINKS: readonly ModuleLink[] = [
  {
    id: "seeband",
    path: `${PATHS.modules}/seeband`,
    icon: "M3 20c3-10 6-14 9-14s6 4 9 14 M3 4c3 6 6 8 9 8s6-2 9-8",
    colorClass: "text-(--accent-blue)",
  },
  {
    id: "thermal",
    path: `${PATHS.modules}/thermal`,
    icon: "M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0z M12 9v8",
    colorClass: "text-(--accent-orange)",
  },
  {
    id: "xrd",
    path: `${PATHS.modules}/xrd`,
    icon: "M3 20h18 M4 18l2-11 2 11 M10 18l1.5-7 1.5 7 M15 18l1-4 1 4 M19 18l.5-2 .5 2",
    colorClass: "text-(--accent-teal)",
  },
  {
    id: "microscopy",
    path: `${PATHS.modules}/microscopy`,
    icon: "M6 18h8 M3 22h18 M14 22a7 7 0 1 0 0-14h-1 M9 14h2 M9 12a2 2 0 0 1-2-2V6h6v4a2 2 0 0 1-2 2z M12 6V3a1 1 0 0 0-1-1H9a1 1 0 0 0-1 1v3",
    colorClass: "text-(--accent-purple)",
  },
];
