/** Typed client for urdf2dt-api. Every value is SI: m, rad (m for prismatic), kg m^2, N m. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly issues: ReadonlyArray<{ code: string; message: string }> = [],
    /** Set when a URDF has several leaves: the tips the user can pick (API 422). */
    readonly leaves: ReadonlyArray<string> = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export interface RobotInfo {
  id: string;
  name: string;
  source_path: string | null;
  base_link: string;
  tip_link: string;
  /** Every leaf that can be the tip, best first (absent from older servers). */
  tip_choices?: string[];
  dof: number;
  joint_names: string[];
  joint_limits: { lower: (number | null)[]; upper: (number | null)[]; units: string };
  link_count: number;
  link_count_note: string;
  warnings: Array<{ code: string; message: string }>;
  inertia_issues: Array<{ code: string; message: string }>;
  q?: number[];
}

export interface Sample { id: string; name: string; path: string }
export interface DhRow {
  joint: string; joint_type: string; a_m: number; alpha_rad: number; d_m: number; theta_offset_rad: number;
  display: { a: string; alpha: string; d: string; theta_offset: string };
}
export interface TreeJoint {
  name: string; parent: string; child: string; type: string; xyz_m: number[]; rpy_rad: number[]; axis: number[];
  limit: { lower: number | null; upper: number | null } | null; mimic: boolean;
}
export interface TreeResponse {
  links: string[]; roots: string[]; joints: TreeJoint[];
  chain: { base: string; tip: string; links: string[] };
}
export interface FkResponse { matrix: number[][]; position_m: number[]; rpy_rad: number[] }
export interface ReportRequest {
  format: "html" | "pdf"; project: string; q?: number[]; precision: number; angle_unit: "rad" | "deg";
}
export interface ReportResponse {
  report_id: number; project: string; format: "html" | "pdf"; generated_at: string; content_sha256: string;
  filename: string; content_base64: string;
}
export interface IkResponse {
  status: string; success: boolean; reason: string; solutions: number[][]; distances: number[];
  position_error_m: number; rotation_error_rad: number;
}
export interface ManipulabilityResponse {
  yoshikawa: number; condition_number: number | null; smallest_singular_value: number; singular: boolean; threshold: number;
}
export interface DynamicsResponse {
  mass_matrix: number[][]; gravity_Nm: number[]; coriolis_Nm: number[];
  inverse_dynamics_Nm?: number[]; forward_dynamics?: number[]; forward_dynamics_error?: string;
}
export interface WorkspaceResponse {
  count: number; points_m: number[][]; points_returned: number; manipulability_points: number[];
  manipulability: { min: number; median: number; max: number }; singular_fraction: number; reach_m: number;
}
export interface FramesResponse { links: Array<{ name: string; matrix: number[][] }>; dh: Array<{ name: string; matrix: number[][] }> }
export interface Visual {
  link: string; kind: "mesh" | "box" | "cylinder" | "sphere" | "unsupported"; origin_xyz_m: number[]; origin_rpy_rad: number[];
  size_m: number[]; note: string; url?: string; format?: "stl" | "obj" | "dae";
}

export type Fetcher = (input: string, init?: RequestInit) => Promise<Response>;

export function createApi(fetcher: Fetcher, base = "/api") {
  async function call<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
    const init: RequestInit = { method, headers: { Accept: "application/json" } };
    if (body !== undefined) {
      init.body = JSON.stringify(body);
      (init.headers as Record<string, string>)["Content-Type"] = "application/json";
    }
    let response: Response;
    try {
      response = await fetcher(`${base}${path}`, init);
    } catch {
      throw new ApiError(0, "unreachable", "The urdf2dt API is not running. Start it with the dev script or python -m urdf2dt_api.");
    }
    const data = (await response.json().catch(() => ({}))) as { error?: { code: string; message: string; issues?: Array<{ code: string; message: string }>; leaves?: string[] } };
    if (!response.ok) {
      const error = data.error ?? { code: "http_error", message: `Request failed with status ${response.status}.` };
      throw new ApiError(response.status, error.code, error.message, error.issues ?? [], error.leaves ?? []);
    }
    return data as T;
  }

  return {
    health: () => call<{ status: string; version: string; open_robots: number }>("GET", "/health"),
    samples: () => call<{ samples: Sample[] }>("GET", "/samples"),
    report: (id: string, body: ReportRequest) => call<ReportResponse>("POST", `/robots/${id}/reports`, body),
    openSample: (id: string) => call<RobotInfo>("POST", "/robots", { sample: id }),
    openPath: (path: string, tip?: string) => call<RobotInfo>("POST", "/robots", tip ? { path, tip } : { path }),
    info: (id: string) => call<RobotInfo>("GET", `/robots/${id}`),
    tree: (id: string) => call<TreeResponse>("GET", `/robots/${id}/tree`),
    dh: (id: string, precision: number) => call<{ rows: DhRow[]; precision: number }>("GET", `/robots/${id}/dh?precision=${precision}`),
    fk: (id: string, q: number[]) => call<FkResponse>("POST", `/robots/${id}/fk`, { q }),
    jacobian: (id: string, q: number[]) => call<{ matrix: number[][]; rows: string[] }>("POST", `/robots/${id}/jacobian`, { q }),
    ik: (id: string, target: number[][], seed: number[] | null, positionOnly = false) =>
      call<IkResponse>("POST", `/robots/${id}/ik`, { target, seed, position_only: positionOnly }),
    manipulability: (id: string, q: number[]) => call<ManipulabilityResponse>("POST", `/robots/${id}/manipulability`, { q }),
    dynamics: (id: string, body: { q: number[]; qd?: number[]; qdd?: number[]; tau?: number[] }) =>
      call<DynamicsResponse>("POST", `/robots/${id}/dynamics`, body),
    workspace: (id: string, count: number, seed: number) =>
      call<WorkspaceResponse>("POST", `/robots/${id}/workspace`, { count, seed, max_points: 3000 }),
    frames: (id: string, q: number[]) => call<FramesResponse>("POST", `/robots/${id}/frames`, { q }),
    visuals: (id: string) => call<{ visuals: Visual[] }>("GET", `/robots/${id}/visuals`),
    saveProject: (id: string, path: string, q: number[]) =>
      call<{ session_id: number; model_id: number }>("POST", "/projects/save", { robot_id: id, path, q }),
    openProject: (path: string, sessionId: number) =>
      call<RobotInfo>("POST", "/projects/open", { path, session_id: sessionId }),
    checkFiles: (paths: string[]) => call<{ existing: string[]; missing: string[] }>("POST", "/files/check", { paths }),
  };
}

export type Api = ReturnType<typeof createApi>;
