/** fetch for the desktop window: its replies carry the real status in X-Status (see urdf2dt-desktop/portable/app_bridge.py). */
export async function appFetch(input: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(input, init);
  const status = Number(response.headers.get("X-Status") ?? response.status);
  return status === response.status ? response
    : new Response(await response.arrayBuffer(), { status, headers: response.headers });
}
