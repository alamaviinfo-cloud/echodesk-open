import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

import {
  buildContentSecurityPolicy,
  cspHeaderName,
  isEmbeddable,
  randomNonce,
  withNonce,
  type CspOptions,
} from "../../server/utils/contentSecurityPolicy";

const BASE: CspOptions = { nonce: "abc123", path: "/today", apiBase: "/api/v1", mediaOrigins: "", reportUri: "", dev: false };

function directives(options: Partial<CspOptions> = {}): Record<string, string[]> {
  return Object.fromEntries(
    buildContentSecurityPolicy({ ...BASE, ...options })
      .split("; ")
      .map((part) => {
        const [name, ...sources] = part.split(" ");
        return [name!, sources];
      }),
  );
}

describe("buildContentSecurityPolicy", () => {
  it("allows inline scripts only with this response's nonce, and no eval", () => {
    const policy = directives();
    expect(policy["script-src"]).toContain("'nonce-abc123'");
    expect(policy["script-src"]).toContain("'self'");
    expect(policy["script-src"]).not.toContain("'unsafe-inline'");
    expect(policy["script-src"]).not.toContain("'unsafe-eval'");
    expect(policy["object-src"]).toEqual(["'none'"]);
    expect(policy["base-uri"]).toEqual(["'self'"]);
  });

  it("allows images from data:, blob: and the configured media origins", () => {
    const policy = directives({ mediaOrigins: "https://api.example.org, https://files.example.org/media/" });
    expect(policy["img-src"]).toEqual(["'self'", "data:", "blob:", "https://api.example.org", "https://files.example.org"]);
  });

  it("names no third-party host at all with the default settings", () => {
    expect(buildContentSecurityPolicy(BASE)).not.toMatch(/https?:/);
  });

  it("lets uploads reach the media origins (presigned part PUTs) and the dev backend", () => {
    expect(directives({ mediaOrigins: "https://files.example.org" })["connect-src"]).toContain("https://files.example.org");
    expect(directives({ dev: true })["connect-src"]).toContain("http://localhost:8000");
    expect(directives()["connect-src"]).not.toContain("http://localhost:8000");
  });

  it("adds the API origin only when the API is not same-origin", () => {
    expect(directives()["connect-src"]).not.toContain("https://api.example.org");
    expect(directives({ apiBase: "https://api.example.org/api/v1" })["connect-src"]).toContain("https://api.example.org");
  });

  it("is never framed, except the embeddable public forms", () => {
    expect(directives()["frame-ancestors"]).toEqual(["'none'"]);
    expect(directives({ path: "/apply/tok-1?embed=1" })["frame-ancestors"]).toEqual(["*"]);
    expect(isEmbeddable("/apply/tok-1?embed=1")).toBe(true);
    expect(isEmbeddable("/applications")).toBe(false);
    expect(isEmbeddable("/today?next=/apply/x")).toBe(false);
  });

  it("lets Vite's hot reload connect in development only", () => {
    expect(directives()["connect-src"]).not.toContain("ws:");
    expect(directives({ dev: true })["connect-src"]).toContain("ws:");
    expect(directives({ dev: true })["img-src"]).toContain("http://localhost:8000");
  });

  it("reports where configured", () => {
    expect(directives()["report-uri"]).toBeUndefined();
    expect(directives({ reportUri: "https://errors.example.org/api/1/security/" })["report-uri"]).toEqual([
      "https://errors.example.org/api/1/security/",
    ]);
  });
});

describe("CSP helpers", () => {
  it("names the header after the mode (report-only by default)", () => {
    expect(cspHeaderName("report-only")).toBe("Content-Security-Policy-Report-Only");
    expect(cspHeaderName("")).toBe("Content-Security-Policy-Report-Only");
    expect(cspHeaderName("enforce")).toBe("Content-Security-Policy");
    expect(cspHeaderName("off")).toBeNull();
  });

  it("stamps the nonce on every script tag Nuxt renders", () => {
    const html = '<script type="module" src="/_nuxt/entry.js"></script><script>window.__NUXT__={}</script><SCRIPT nonce="x">a</SCRIPT>';
    expect(withNonce(html, "n1")).toBe(
      '<script nonce="n1" type="module" src="/_nuxt/entry.js"></script><script nonce="n1">window.__NUXT__={}</script><SCRIPT nonce="x">a</SCRIPT>',
    );
  });

  it("makes a fresh, unguessable nonce each time", () => {
    const a = randomNonce();
    expect(a).toMatch(/^[A-Za-z0-9+/]{22}==$/);
    expect(randomNonce()).not.toBe(a);
  });
});

describe("nuxt.config", () => {
  const config = readFileSync(resolve(__dirname, "../../nuxt.config.ts"), "utf8");

  it("talks to the API on the same origin, through the dev proxy in development", () => {
    expect(config).toMatch(/apiBase: "\/api\/v1"/);
    expect(config).toMatch(/devProxy:[\s\S]*"\/api": \{ target: "http:\/\/localhost:8000\/api" \}/);
  });

  it("serves Inter itself", () => {
    expect(config).toContain("@fontsource-variable/inter");
    expect(config).not.toMatch(/fonts\.googleapis|fonts\.gstatic/);
  });
});
