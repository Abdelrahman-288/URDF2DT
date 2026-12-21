// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createApi, RobotInfo } from "../lib/api";
import { RECENT_KEY } from "../lib/recent";
import { Session } from "../state/session";
import { openPalette } from "../ui/palette";
import { Command } from "../lib/commands";
import { Ctx } from "./context";
import { mountStart } from "./start";
import { mountDynamics } from "./dynamics";
import { mountSettings } from "./settings";
import { mountReports, REPORT_PROJECT_KEY } from "./reports";
import { mountKinematics } from "./kinematics";

function ctxWith(fetchImpl: (url: string) => { status: number; body: unknown } | "down", session = new Session()) {
  const api = createApi(async (url: string) => {
    const r = fetchImpl(url);
    if (r === "down") throw new TypeError("offline");
    return new Response(JSON.stringify(r.body), { status: r.status, headers: { "Content-Type": "application/json" } });
  });
  const go = vi.fn();
  const notify = vi.fn();
  const ctx: Ctx = { api, session, go, notify };
  return { ctx, go, notify };
}

const flush = () => new Promise((r) => setTimeout(r, 0));

describe("Start screen", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.body.innerHTML = "<div id='root'></div>";
  });

  it("shows the designed empty state when there are no recent items", async () => {
    const root = document.getElementById("root") as HTMLElement;
    const { ctx } = ctxWith(() => ({ status: 200, body: { existing: [], missing: [] } }));
    mountStart(root, ctx);
    await flush();
    expect(root.querySelector('[data-state="empty"]')?.textContent).toContain("No recent robots");
    expect(root.textContent).toContain("Open the sample arm");
  });

  it("lists only the recent items that still exist, and offers to remove the missing ones", async () => {
    window.localStorage.setItem(RECENT_KEY, JSON.stringify([
      { path: "/here/arm.urdf", name: "arm", openedAt: "1" },
      { path: "/gone/old.urdf", name: "old", openedAt: "2" },
    ]));
    const root = document.getElementById("root") as HTMLElement;
    const { ctx } = ctxWith(() => ({ status: 200, body: { existing: ["/here/arm.urdf"], missing: ["/gone/old.urdf"] } }));
    mountStart(root, ctx);
    await flush();
    await flush();
    const items = [...root.querySelectorAll(".recent-item")].map((b) => b.getAttribute("data-open-path"));
    expect(items).toEqual(["/here/arm.urdf"]);
    expect(root.textContent).toContain("1 recent item is missing");
    expect(root.querySelector('[data-action="remove-missing"]')).not.toBeNull();
  });

  it("shows an error state with a plain message when the API is not running", async () => {
    const root = document.getElementById("root") as HTMLElement;
    const { ctx } = ctxWith(() => "down");
    window.localStorage.setItem(RECENT_KEY, JSON.stringify([{ path: "/x.urdf", name: "x", openedAt: "1" }]));
    mountStart(root, ctx);
    await flush();
    await flush();
    expect(root.querySelector('[data-state="error"]')?.textContent).toContain("not running");
  });

  it("opens the sample, stores it in recent and goes to the workspace", async () => {
    const root = document.getElementById("root") as HTMLElement;
    const info = { id: "r1", name: "ur5_serial", source_path: "/robots/ur5.urdf", dof: 6 } as unknown as RobotInfo;
    const { ctx, go } = ctxWith((url) => (url.endsWith("/robots") ? { status: 200, body: info } : { status: 200, body: { existing: [], missing: [] } }));
    mountStart(root, ctx);
    await flush();
    (root.querySelector('[data-action="open-sample"]') as HTMLButtonElement).click();
    await flush();
    await flush();
    expect(ctx.session.robot?.id).toBe("r1");
    expect(go).toHaveBeenCalledWith("workspace");
    expect(window.localStorage.getItem(RECENT_KEY)).toContain("/robots/ur5.urdf");
  });
});

describe("Dynamics screen", () => {
  it("explains missing inertia instead of showing zeros as physics", () => {
    document.body.innerHTML = "<div id='root'></div>";
    const session = new Session();
    session.open({
      id: "r1", name: "ur5", dof: 2, q: [0, 0], link_count: 3, link_count_note: "",
      inertia_issues: [{ code: "inertial_missing", message: "no inertial" }, { code: "inertial_missing", message: "no inertial" }],
      joint_names: ["a", "b"], joint_limits: { lower: [null, null], upper: [null, null], units: "" },
      warnings: [], base_link: "w", tip_link: "t", source_path: null,
    } as unknown as RobotInfo);
    const root = document.getElementById("root") as HTMLElement;
    mountDynamics(root, { api: createApi(async () => new Response("{}")), session, go: vi.fn(), notify: vi.fn() });
    expect(root.querySelector('[data-state="warning"]')?.textContent).toContain("No inertial data for 2 links");
  });

  it("names a massless tool frame in a note when the moving links have inertia", () => {
    document.body.innerHTML = "<div id='root'></div>";
    const session = new Session();
    session.open({
      id: "r1", name: "ur5", dof: 2, q: [0, 0], link_count: 3, link_count_note: "",
      inertia_issues: [{ code: "inertial_missing", message: "Link 'tool0' has no <inertial>; treated as massless." }],
      joint_names: ["a", "b"], joint_limits: { lower: [null, null], upper: [null, null], units: "" },
      warnings: [], base_link: "w", tip_link: "t", source_path: null,
    } as unknown as RobotInfo);
    const root = document.getElementById("root") as HTMLElement;
    mountDynamics(root, { api: createApi(async () => new Response("{}")), session, go: vi.fn(), notify: vi.fn() });
    expect(root.querySelector('[data-state="warning"]')).toBeNull();
    expect(root.querySelector(".notice")?.textContent).toContain("tool0");
  });
});

describe("command palette", () => {
  it("filters, moves with the arrow keys and runs the chosen command on Enter", () => {
    document.body.innerHTML = "";
    const first = vi.fn();
    const second = vi.fn();
    const commands: Command[] = [
      { id: "a", title: "Undo", group: "Edit", run: first },
      { id: "b", title: "Go to Dynamics", group: "Navigate", run: second },
    ];
    openPalette(commands);
    const input = document.querySelector<HTMLInputElement>(".palette-input")!;
    input.value = "dyn";
    input.dispatchEvent(new Event("input"));
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledTimes(1);
    expect(document.querySelector(".palette")).toBeNull();
  });

  it("closes on Escape without running anything", () => {
    document.body.innerHTML = "";
    const run = vi.fn();
    openPalette([{ id: "a", title: "Undo", group: "Edit", run }]);
    document.querySelector<HTMLInputElement>(".palette-input")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    expect(run).not.toHaveBeenCalled();
    expect(document.querySelector(".palette")).toBeNull();
  });
});

describe("Settings screen", () => {
  it("shows the restored precision after undo, while the screen is open", () => {
    document.body.innerHTML = "<div id='root'></div>";
    const root = document.getElementById("root") as HTMLElement;
    const session = new Session();
    session.open({ id: "r1", name: "arm", dof: 1, joint_names: ["j1"] } as unknown as RobotInfo);
    const { ctx } = ctxWith(() => ({ status: 200, body: {} }), session);
    mountSettings(root, ctx);
    const precision = () => (root.querySelector('input[name="precision"]') as HTMLInputElement).value;
    session.setSettings({ ...session.settings, precision: 6 });
    expect(precision()).toBe("6");
    session.undo();
    expect(precision()).toBe("4");
  });
});

describe("Start screen tip choice", () => {
  it("offers the leaves when the URDF has several and defaults to tool0", async () => {
    window.localStorage.clear();
    document.body.innerHTML = "<div id='root'></div>";
    const root = document.getElementById("root") as HTMLElement;
    const { ctx } = ctxWith(() => ({
      status: 422,
      body: { error: { code: "invalid_input", message: "Choose tip=", leaves: ["base", "tool0", "ee_link"] } },
    }));
    mountStart(root, ctx);
    await flush();
    const input = root.querySelector<HTMLInputElement>("#path-input")!;
    input.value = "/robots/ur5_upstream.urdf";
    root.querySelector("form.open-path")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await flush();
    await flush();
    const select = root.querySelector<HTMLSelectElement>('form[data-form="tip"] select[name="tip"]')!;
    expect([...select.options].map((o) => o.value)).toEqual(["base", "tool0", "ee_link"]);
    expect(select.value).toBe("tool0");
  });
});

describe("Kinematics screen", () => {
  it("accepts an IK target with four decimals (the prefilled pose), so Solve is not blocked", () => {
    document.body.innerHTML = "<div id='root'></div>";
    const session = new Session();
    session.open({
      id: "r1", name: "arm", dof: 1, q: [0], link_count: 2, link_count_note: "", inertia_issues: [],
      joint_names: ["a"], joint_limits: { lower: [-1], upper: [1], units: "" },
      warnings: [], base_link: "w", tip_link: "t", source_path: null,
    } as unknown as RobotInfo);
    const root = document.getElementById("root") as HTMLElement;
    mountKinematics(root, { api: createApi(async () => new Response("{}", { status: 500 })), session, go: vi.fn(), notify: vi.fn() });
    const form = root.querySelector<HTMLFormElement>('form[data-form="ik"]')!;
    for (const [name, value] of [["x", "0.0880"], ["y", "0.0000"], ["z", "0.8676"]]) {
      (form.elements.namedItem(name) as HTMLInputElement).value = value;
    }
    expect(form.checkValidity()).toBe(true);
  });
});

describe("Reports screen", () => {
  it("creates the report, shows where it is stored and its digest", async () => {
    window.localStorage.clear();
    document.body.innerHTML = "<div id='root'></div>";
    const root = document.getElementById("root") as HTMLElement;
    const session = new Session();
    session.open({ id: "r1", name: "arm", dof: 1, joint_names: ["j1"] } as unknown as RobotInfo);
    const { ctx } = ctxWith(() => ({
      status: 200,
      body: {
        report_id: 7, project: "/p.sqlite", format: "html", generated_at: "2026-12-20T10:00:00+00:00",
        content_sha256: "ab12", filename: "arm-report.html", content_base64: btoa("<!DOCTYPE html><p>x</p>"),
      },
    }), session);
    (URL as unknown as { createObjectURL: () => string }).createObjectURL = () => "blob:test";
    mountReports(root, ctx);
    (root.querySelector('input[name="project"]') as HTMLInputElement).value = "/p.sqlite";
    root.querySelector("form.report-form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await flush();
    await flush();
    expect(root.textContent).toContain("report 7 in /p.sqlite");
    expect(root.textContent).toContain("ab12");
    expect(root.querySelector("iframe")!.getAttribute("sandbox")).toBe("");
    expect(window.localStorage.getItem(REPORT_PROJECT_KEY)).toBe("/p.sqlite");
  });
});
