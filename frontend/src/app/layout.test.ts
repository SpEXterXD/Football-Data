import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

describe("root layout", () => {
  it("imports globals.css — regression for the previously unstyled app", () => {
    // The design tokens live in globals.css; when this import went missing the
    // entire app rendered unstyled and only a browser screenshot revealed it.
    const source = readFileSync(join(__dirname, "layout.tsx"), "utf-8");
    expect(source).toContain('import "./globals.css"');
  });
});
