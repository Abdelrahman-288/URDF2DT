import { describe, expect, it } from "vitest";
import { ApiError, createApi } from "./api";

function fakeFetch(handler: (url: string, init: RequestInit) => { status: number; body: unknown } | "down") {
  const calls: Array<{ url: string; init: RequestInit }> = [];
  const fetcher = async (url: string, init: RequestInit = {}) => {
    calls.push({ url, init });
    const result = handler(url, init);
    if (result === "down") throw new TypeError("fetch failed");
    return new Response(JSON.stringify(result.body), { status: result.status, headers: { "Content-Type": "application/json" } });
  };
  return { fetcher, calls };
}

describe("api client", () => {
  it("posts JSON to the right path and returns the body", async () => {
    const { fetcher, calls } = fakeFetch(() => ({ status: 200, body: { id: "r1" } }));
    const api = createApi(fetcher);
    await expect(api.openSample("ur5")).resolves.toEqual({ id: "r1" });
    expect(calls[0].url).toBe("/api/robots");
    expect(calls[0].init.method).toBe("POST");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ sample: "ur5" });
  });

  it("turns the API error envelope into an ApiError with code and issues", async () => {
    const { fetcher } = fakeFetch(() => ({
      status: 422,
      body: { error: { code: "invalid_urdf", message: "The URDF was rejected.", issues: [{ code: "malformed_xml", message: "bad" }] } },
    }));
    const error = await createApi(fetcher).openPath("/x.urdf").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).code).toBe("invalid_urdf");
    expect((error as ApiError).issues).toEqual([{ code: "malformed_xml", message: "bad" }]);
  });

  it("says plainly when the API is not running", async () => {
    const { fetcher } = fakeFetch(() => "down");
    const error = (await createApi(fetcher).health().catch((e: unknown) => e)) as ApiError;
    expect(error.code).toBe("unreachable");
    expect(error.message).toMatch(/did not answer/);
  });

  it("builds the DH query with the chosen precision", async () => {
    const { fetcher, calls } = fakeFetch(() => ({ status: 200, body: { rows: [], precision: 2 } }));
    await createApi(fetcher).dh("r1", 2);
    expect(calls[0].url).toBe("/api/robots/r1/dh?precision=2");
  });

  it("falls back to a generic message when an error has no body", async () => {
    const fetcher = async () => new Response("oops", { status: 500 });
    const error = (await createApi(fetcher).health().catch((e: unknown) => e)) as ApiError;
    expect(error.status).toBe(500);
    expect(error.code).toBe("http_error");
  });
});
