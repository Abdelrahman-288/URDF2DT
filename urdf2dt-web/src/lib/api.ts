/** Typed client for urdf2dt-api. Every value is SI: m, rad (m for prismatic), kg m^2, N m. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly issues: ReadonlyArray<{ code: string; message: string }> = [],
    /** Set when a URDF has several leaves: the tips the user can pick (API 422). */
    readonly leaves: ReadonlyArray<string> = [],
    /** What would be changed to make a rejected URDF open; the user decides. */
    readonly repairs: ReadonlyArray<string> = [],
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
  joint_types: string[];
  linked_joints: Array<{ joint: string; follows: string; multiplier: number; offset: number }>;
  mass_estimated: boolean;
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
  limit: { lower: number | null; upper: number | null } | null; mimic: boolean; velocity?: number | null; effort?: number | null;
}
export interface TreeResponse {
  links: string[]; roots: string[]; joints: TreeJoint[]; mass_kg?: Record<string, number>;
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
  status: string; success: boolean; reason: string; solutions: number[][]; distances: number[]; closest: number[] | null;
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
export interface FramesResponse { links: Array<{ name: string; matrix: number[][] }>; dh: Array<{ name: string; matrix: number[][] }>; others: Array<{ name: string; matrix: number[][] }> }
export interface Visual {
  link: string; kind: "mesh" | "box" | "cylinder" | "sphere" | "unsupported"; origin_xyz_m: number[]; origin_rpy_rad: number[];
  size_m: number[]; note: string; scale?: number[]; url?: string; format?: "stl" | "obj" | "dae";
}

/** One changed value: x, y, z, lower, upper, velocity or effort of a joint, or mass of a link. SI units. */
export interface Edit { element: string; field: string; value: number }
export interface OpenOptions { tip?: string; repair?: boolean; estimate_mass?: boolean; edits?: Edit[] }
/** Stands still near the robot. box: x, y, z; cylinder: radius, height; sphere: radius. */
export interface Obstacle { name: string; kind: "box" | "cylinder" | "sphere"; size_m: number[]; xyz_m: number[]; rpy_rad: number[] }
export interface Contact { a: string; b: string; distance_m: number; touching: boolean }
export interface CheckResponse {
  contacts: Contact[]; near_limits: Array<{ joint: string; room: number; outside: boolean }>; singular: boolean;
  /** false while the exact shapes are still being prepared: one hull per part is used until then. */
  exact?: boolean;
  smallest_singular_value: number; links_without_shape: string[]; links_with_shape: number; always_touching: string[][];
}
export interface MotionResponse {
  t: number[]; q: number[][]; qd: number[][]; qdd: number[][]; tau: number[][]; tool_m: number[][]; duration_s: number;
  waypoints: number[][]; waypoint_times: number[]; collisions: Array<{ a: string; b: string; from_s: number }>; assumed_speed: string[];
  note: string | null;
}
export interface MotionRequest {
  poses: number[][]; speed: number; floor_m: number | null; avoid: boolean; path: "stop" | "smooth" | "line";
  turn_acceleration: number; slide_acceleration: number; obstacles: Obstacle[];
}
export interface PayloadResponse {
  joints: Array<{ joint: string; limit: number | null; own: number; loaded: number; here: number; share_over: number }>;
  max_here_kg: number | null; max_everywhere_kg: number | null;
}
export interface Summary {
  reach_m: number; mass_kg: number; tool_speed_m_s: number | null; payload_kg: number | null;
  joints: Array<{ joint: string; type: string; lower: number | null; upper: number | null; speed: number | null; effort: number | null; own_torque: number }>;
}
export interface SimulationResponse {
  t: number[]; q: number[][]; qd: number[][]; tau: number[][]; kinetic_J: number[]; tool_m: number[][]; stopped: string | null;
}
export interface BalanceResponse {
  mass_kg: number; centre_m: number[]; support_links: string[]; support_m: number[][]; margin_m: number; stands: boolean;
}
export interface VehicleParameter { name: string; label: string; value: number; min: number; max: number }
export interface VehicleRun { t: number[]; series: Record<string, number[]>; path_m: number[][]; summary: string }
export interface Note { id: number; author: string; body: string; resolved: boolean; created_at: string }
export interface Library {
  path: string; exists: boolean;
  sessions: Array<{ id: number; name: string; robot: string; updated_at: string; old_app: boolean; notes: Note[] }>;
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
      throw new ApiError(0, "unreachable", "The robot engine did not answer. Close URDF2DT and open it again.");
    }
    const data = (await response.json().catch(() => ({}))) as { error?: { code: string; message: string; issues?: Array<{ code: string; message: string }>; leaves?: string[]; repairs?: string[] } };
    if (!response.ok) {
      const error = data.error ?? { code: "http_error", message: `Request failed with status ${response.status}.` };
      throw new ApiError(response.status, error.code, error.message, error.issues ?? [], error.leaves ?? [], error.repairs ?? []);
    }
    return data as T;
  }

  return {
    health: () => call<{ status: string; version: string; open_robots: number }>("GET", "/health"),
    samples: () => call<{ samples: Sample[] }>("GET", "/samples"),
    report: (id: string, body: ReportRequest) => call<ReportResponse>("POST", `/robots/${id}/reports`, body),
    openSample: (id: string) => call<RobotInfo>("POST", "/robots", { sample: id }),
    openPath: (path: string, options: OpenOptions = {}) => call<RobotInfo>("POST", "/robots", { path, ...options }),
    /** The open robot again with other options; repairs and changes made so far are kept. */
    reopen: (id: string, options: OpenOptions) => call<RobotInfo>("POST", "/robots", { robot_id: id, ...options }),
    info: (id: string) => call<RobotInfo>("GET", `/robots/${id}`),
    tree: (id: string) => call<TreeResponse>("GET", `/robots/${id}/tree`),
    dh: (id: string, precision: number) => call<{ rows: DhRow[]; precision: number }>("GET", `/robots/${id}/dh?precision=${precision}`),
    fk: (id: string, q: number[]) => call<FkResponse>("POST", `/robots/${id}/fk`, { q }),
    jacobian: (id: string, q: number[]) => call<{ matrix: number[][]; rows: string[] }>("POST", `/robots/${id}/jacobian`, { q }),
    ik: (id: string, target: number[][], seed: number[] | null, positionOnly = false) =>
      call<IkResponse>("POST", `/robots/${id}/ik`, { target, seed, position_only: positionOnly }),
    /** One quick attempt from the current pose: what the arm does while its tool is dragged. */
    ikFollow: (id: string, target: number[][], seed: number[], positionOnly: boolean) =>
      call<IkResponse>("POST", `/robots/${id}/ik`, { target, seed, position_only: positionOnly, follow: true }),
    check: (id: string, q: number[], floor: number | null, obstacles: Obstacle[] = []) =>
      call<CheckResponse>("POST", `/robots/${id}/check`, { q, floor_m: floor, obstacles }),
    payload: (id: string, q: number[], mass: number, offset: number[]) =>
      call<PayloadResponse>("POST", `/robots/${id}/payload`, { q, mass_kg: mass, offset_m: offset }),
    summary: (id: string) => call<Summary>("GET", `/robots/${id}/summary`),
    checkForUpdate: () => call<{ current: string; latest: string; newer: boolean; url: string }>("POST", "/update/check"),
    motion: (id: string, body: MotionRequest) =>
      call<MotionResponse>("POST", `/robots/${id}/motion`, body),
    simulate: (id: string, body: { q: number[]; mode: "free" | "hold"; target?: number[]; seconds: number; damping: number }) =>
      call<SimulationResponse>("POST", `/robots/${id}/simulate`, body),
    balance: (id: string, q: number[]) => call<BalanceResponse>("POST", `/robots/${id}/balance`, { q }),
    exportAs: (id: string, kind: string) => call<{ filename: string; content_base64: string }>("POST", `/robots/${id}/export`, { kind }),
    vehicles: () => call<{ vehicles: Record<string, VehicleParameter[]> }>("GET", "/vehicles"),
    runVehicle: (kind: string, parameters: Record<string, number>, seconds: number) =>
      call<VehicleRun>("POST", "/vehicles/run", { kind, parameters, seconds }),
    defaultLibrary: () => call<{ path: string }>("GET", "/projects/default"),
    library: (path: string) => call<Library>("POST", "/projects/list", { path }),
    importProject: (path: string, source: string) => call<Library & { session_id: number }>("POST", "/projects/import", { path, source }),
    addNote: (path: string, sessionId: number, author: string, body: string) =>
      call<Library>("POST", "/projects/notes", { path, session_id: sessionId, author, body }),
    resolveNote: (path: string, noteId: number, resolved: boolean) =>
      call<Library>("POST", "/projects/notes/resolve", { path, note_id: noteId, resolved }),
    manipulability: (id: string, q: number[]) => call<ManipulabilityResponse>("POST", `/robots/${id}/manipulability`, { q }),
    dynamics: (id: string, body: { q: number[]; qd?: number[]; qdd?: number[]; tau?: number[] }) =>
      call<DynamicsResponse>("POST", `/robots/${id}/dynamics`, body),
    workspace: (id: string, count: number, seed: number) =>
      call<WorkspaceResponse>("POST", `/robots/${id}/workspace`, { count, seed, max_points: 3000 }),
    frames: (id: string, q: number[]) => call<FramesResponse>("POST", `/robots/${id}/frames`, { q }),
    visuals: (id: string) => call<{ visuals: Visual[] }>("GET", `/robots/${id}/visuals`),
    saveProject: (id: string, path: string, q: number[], name: string) =>
      call<{ session_id: number; model_id: number }>("POST", "/projects/save", { robot_id: id, path, q, name }),
    openProject: (path: string, sessionId: number) =>
      call<RobotInfo>("POST", "/projects/open", { path, session_id: sessionId }),
    checkFiles: (paths: string[]) => call<{ existing: string[]; missing: string[] }>("POST", "/files/check", { paths }),
  };
}

export type Api = ReturnType<typeof createApi>;
