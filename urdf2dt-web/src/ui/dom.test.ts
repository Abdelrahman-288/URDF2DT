import { describe, expect, it } from "vitest";
import { button, esc, parseList, stateBlock } from "./dom";

describe("dom helpers", () => {
  it("escapes markup in text", () => {
    expect(esc('<img src=x onerror="a">&')).toBe("&lt;img src=x onerror=&quot;a&quot;&gt;&amp;");
  });

  it("parses comma or space separated numbers", () => {
    expect(parseList("1, 2.5 -3")).toEqual([1, 2.5, -3]);
    expect(parseList("")).toEqual([]);
    expect(parseList("1, x")).toBeNull();
  });

  it("builds a state block with its kind and an alert role for errors", () => {
    const html = stateBlock({ kind: "error", title: "Could not open", body: "Missing <file>" });
    expect(html).toContain('data-state="error"');
    expect(html).toContain('role="alert"');
    expect(html).toContain("<p>Missing <file></p>");
  });
});

describe("button", () => {
  it("is a plain button by default and a submit button when asked", () => {
    expect(button("Go")).toContain('type="button"');
    const submit = button("Solve", 'type="submit"');
    expect(submit).toContain('type="submit"');
    expect(submit).not.toContain('type="button"');
  });
});
