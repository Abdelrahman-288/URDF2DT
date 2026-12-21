import { afterEach, describe, expect, it, vi } from "vitest";
import { startApp } from "./app";

afterEach(() => {
  vi.unstubAllGlobals();
  location.hash = "";
});

describe("screen switching", () => {
  it("drops a screen's listeners when another screen is shown", async () => {
    // Every request fails fast: this test is about the DOM, not the API.
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("offline"))));
    location.hash = "#/start";
    const root = document.createElement("div");
    document.body.append(root);
    startApp(root);
    const startScreen = root.querySelector("#screen");

    location.hash = "#/structure";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    await Promise.resolve();
    const screen = root.querySelector<HTMLElement>("#screen")!;
    expect(screen).not.toBe(startScreen);

    // A form without a "path" field: the Start screen's submit handler used to read it and throw.
    const errors: unknown[] = [];
    const onError = (event: ErrorEvent) => errors.push(event.error);
    window.addEventListener("error", onError);
    const form = document.createElement("form");
    screen.append(form);
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    window.removeEventListener("error", onError);
    expect(errors).toEqual([]);
  });
});
