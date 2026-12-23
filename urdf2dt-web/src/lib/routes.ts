/** Screens and the four-group menu (plan 4c: Model, Simulate, Verify, Share). */

export type Route = "start" | "workspace" | "structure" | "kinematics" | "dynamics" | "analysis" | "motion" | "simulation" | "vehicles"
  | "edit" | "compare" | "projects" | "reports" | "export" | "settings";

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
  motion: { route: "motion", title: "Motion" },
  simulation: { route: "simulation", title: "Simulation" },
  vehicles: { route: "vehicles", title: "Vehicles" },
  edit: { route: "edit", title: "Edit robot" },
  compare: { route: "compare", title: "Compare" },
  projects: { route: "projects", title: "Projects" },
  export: { route: "export", title: "Export" },
  reports: { route: "reports", title: "Reports" },
  settings: { route: "settings", title: "Settings", shortcut: "Alt+7" },
};

export interface MenuGroup {
  name: string;
  items: Array<{ title: string; route: Route }>;
}

export const MENU: MenuGroup[] = [
  {
    name: "Model",
    items: [
      { title: "Workspace", route: "workspace" },
      { title: "Structure", route: "structure" },
      { title: "Kinematics", route: "kinematics" },
      { title: "Dynamics", route: "dynamics" },
      { title: "Edit robot", route: "edit" },
    ],
  },
  {
    name: "Simulate",
    items: [
      { title: "Motion", route: "motion" },
      { title: "Simulation", route: "simulation" },
      { title: "Vehicles", route: "vehicles" },
    ],
  },
  { name: "Verify", items: [{ title: "Analysis", route: "analysis" }, { title: "Compare", route: "compare" }] },
  {
    name: "Share",
    items: [{ title: "Projects", route: "projects" }, { title: "Reports", route: "reports" }, { title: "Export", route: "export" }],
  },
];

export function parseRoute(hash: string): Route {
  const name = hash.replace(/^#\/?/, "").split("?")[0] as Route;
  return name in ROUTES ? name : "start";
}

export function routeHash(route: Route): string {
  return `#/${route}`;
}
