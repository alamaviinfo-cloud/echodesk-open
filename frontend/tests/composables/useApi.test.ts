import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useApi } from "~/composables/useApi";
import { resetAuthRuntime, useAuth } from "~/composables/useAuth";
import { resetAuthChannel } from "~/utils/authSync";

const fetchMock = vi.fn();
const json = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });
const EXPIRES = () => new Date(Date.now() + 15 * 60_000).toISOString();
let auth: ReturnType<typeof useAuth>;

beforeEach(async () => {
  localStorage.clear();
  sessionStorage.clear();
  resetAuthRuntime();
  resetAuthChannel();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("BroadcastChannel", undefined);
  (globalThis as unknown as { navigateTo: unknown }).navigateTo = vi.fn();
  // One auth instance shared by useApi and the test, as useState shares it in the app.
  auth = useAuth();
  (globalThis as unknown as { useAuth: unknown }).useAuth = () => auth;
  auth.setTokens({ access_token: "expired", access_token_expires: EXPIRES(), refresh_token_expires: EXPIRES() });
});

afterEach(() => {
  resetAuthRuntime();
  vi.unstubAllGlobals();
});

function header(call: number, name: string): string | null {
  return new Headers(fetchMock.mock.calls[call]![1].headers).get(name);
}

describe("useApi", () => {
  it("keeps the counts a refusal carries next to its code (a 409 asking to confirm)", async () => {
    fetchMock.mockResolvedValueOnce(json(409, { detail: "error.chat.widen_unconfirmed", added: 37, audience: { staff: 40, volunteers: 0, externals: 2 } }));
    await expect(useApi().patch("/charities/c/chat/conversations/x", { visibility: "public" })).rejects.toEqual({
      detail: "error.chat.widen_unconfirmed", status: 409, added: 37, audience: { staff: 40, volunteers: 0, externals: 2 },
    });
    fetchMock.mockResolvedValueOnce(json(400, ["not", "an object"]));
    await expect(useApi().get("/x")).rejects.toEqual({ detail: "errors.generic", status: 400 });
  });

  it("reads a private file's bytes with its ETag and name, and revalidates them", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(new Blob(["png"]), { status: 200, headers: { ETag: '"p1"', "Content-Disposition": 'attachment; filename="afis-kis-square.png"' } }),
    );
    const fresh = await useApi().getBlob("/poster");
    expect(fresh).toMatchObject({ notModified: false, etag: '"p1"', fileName: "afis-kis-square.png" });
    expect(fresh.notModified === false && (await fresh.blob.text())).toBe("png");
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 304, headers: { ETag: '"p1"' } }));
    expect(await useApi().getBlob("/poster", '"p1"')).toEqual({ notModified: true, etag: '"p1"' });
    expect(header(1, "If-None-Match")).toBe('"p1"');
  });

  it("revalidates with If-None-Match: a 304 says the kept copy is current", async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ rows: 1 }), { status: 200, headers: { ETag: 'W/"abc"' } }));
    expect(await useApi().getConditional("/sync")).toEqual({ notModified: false, data: { rows: 1 }, etag: 'W/"abc"' });
    expect(header(0, "If-None-Match")).toBeNull();
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 304, headers: { ETag: 'W/"abc"' } }));
    expect(await useApi().getConditional("/sync", 'W/"abc"')).toEqual({ notModified: true, etag: 'W/"abc"' });
    expect(header(1, "If-None-Match")).toBe('W/"abc"');
    // A plain GET still treats a 304 as the error it would be there.
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 304 }));
    await expect(useApi().get("/sync")).rejects.toMatchObject({ status: 304 });
  });

  it("marks every call as the web app's and sends the token, same origin with cookies", async () => {
    fetchMock.mockResolvedValueOnce(json(200, { ok: true }));
    expect(await useApi().get("/things")).toEqual({ ok: true });
    expect(fetchMock.mock.calls[0]![0]).toBe("http://localhost:8000/api/v1/things");
    expect(header(0, "Authorization")).toBe("Bearer expired");
    expect(header(0, "X-Requested-With")).toBe("echodesk");
    expect(fetchMock.mock.calls[0]![1].credentials).toBe("include");
  });

  it("on 401 refreshes through the cookie and retries once with the new token", async () => {
    fetchMock
      .mockResolvedValueOnce(json(401, { detail: "error.auth.invalid_credentials" }))
      .mockResolvedValueOnce(json(200, { access_token: "fresh", access_token_expires: EXPIRES() }))
      .mockResolvedValueOnce(json(200, { id: 1 }));
    expect(await useApi().post("/things", { a: 1 })).toEqual({ id: 1 });
    expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
      "http://localhost:8000/api/v1/things",
      "http://localhost:8000/api/v1/auth/token/refresh",
      "http://localhost:8000/api/v1/things",
    ]);
    expect(header(2, "Authorization")).toBe("Bearer fresh");
    expect(fetchMock.mock.calls[2]![1].body).toBe(JSON.stringify({ a: 1 }));
    expect(auth.accessToken.value).toBe("fresh");
  });

  it("parallel 401s share one refresh", async () => {
    let refreshCalls = 0;
    fetchMock.mockImplementation((url: string, init: RequestInit) => {
      if (url.endsWith("/auth/token/refresh")) {
        refreshCalls += 1;
        return Promise.resolve(json(200, { access_token: "fresh", access_token_expires: EXPIRES() }));
      }
      const bearer = new Headers(init.headers).get("Authorization");
      return Promise.resolve(bearer === "Bearer fresh" ? json(200, { url }) : json(401));
    });
    const api = useApi();
    const results = await Promise.all([api.get("/a"), api.get("/b"), api.get("/c")]);
    expect(results).toHaveLength(3);
    expect(refreshCalls).toBe(1);
  });

  it("a refused refresh signs out and goes to the login page", async () => {
    fetchMock
      .mockResolvedValueOnce(json(401))
      .mockResolvedValueOnce(json(401, { detail: "error.auth.invalid_refresh_token" }))
      .mockResolvedValue(new Response(null, { status: 204 })); // POST /auth/logout
    await expect(useApi().get("/things")).rejects.toEqual({ detail: "error.auth.invalid_refresh_token", status: 401 });
    expect(auth.isAuthenticated.value).toBe(false);
    expect(navigateTo).toHaveBeenCalledWith("/auth/login");
  });

  it("a failed refresh (server restarting) fails only this call", async () => {
    fetchMock.mockResolvedValueOnce(json(401, { detail: "error.auth.invalid_credentials" })).mockResolvedValueOnce(json(502));
    await expect(useApi().get("/things")).rejects.toMatchObject({ status: 401 });
    expect(auth.isAuthenticated.value).toBe(true);
    expect(navigateTo).not.toHaveBeenCalled();
  });

});
