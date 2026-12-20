/** Screens and the four-group menu (plan 4c: Model, Simulate, Verify, Share). Simulate and Share wait for 1.0+. */

export type Route = "start" | "workspace" | "structure" | "kinematics" | "dynamics" | "analysis" | "reports" | "settings";

export interface RouteInfo {
  route: Route;
  title: string;
  shortcut?: string;
}

export const ROUTES: Record<Route, RouteInfo> = {
  start: { route: "start", title: "Start", shortcut: "Alt+1" },
  workspace: { route: "workspace", title: "Workspace", shortcut: "Alt+2" },
  structure: { route: "structure", title: "Structure", shortcut: "Alt+3" },
  kinematics: { route: "kinematics", title: "Kinematics", shortcut: "Alt+4" },
  dynamics: { route: "dynamics", title: "Dynamics", shortcut: "Alt+5" },
  analysis: { route: "analysis", title: "Analysis", shortcut: "Alt+6" },
  reports: { route: "reports", title: "Reports" },
  settings: { route: "settings", title: "Settings", shortcut: "Alt+7" },
};

export interface MenuGroup {
  name: string;
  items: Array<{ title: string; route?: Route; note?: string }>;
}

export const MENU: MenuGroup[] = [
  {
    name: "Model",
    items: [
      { title: "Workspace", route: "workspace" },
      { title: "Structure", route: "structure" },
      { title: "Kinematics", route: "kinematics" },
      { title: "Dynamics", route: "dynamics" },
    ],
  },
  {
    name: "Simulate",
    items: [
      { title: "Motion", note: "after 1.0" },
      { title: "Simulation", note: "after 1.0" },
      { title: "Studies", note: "after 1.0" },
    ],
  },
  { name: "Verify", items: [{ title: "Analysis", route: "analysis" }, { title: "Validation", note: "after 1.0" }] },
  {
    name: "Share",
    items: [{ title: "Reports", route: "reports" }, { title: "Review", note: "after 1.0" }, { title: "Integrate", note: "after 1.0" }],
  },
];

export function parseRoute(hash: string): Route {
  const name = hash.replace(/^#\/?/, "").split("?")[0] as Route;
  return name in ROUTES ? name : "start";
}

export function routeHash(route: Route): string {
  return `#/${route}`;
}
