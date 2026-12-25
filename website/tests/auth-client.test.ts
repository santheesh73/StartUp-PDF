import { afterEach, describe, expect, it, vi } from "vitest";
import { StartupPdfApiClient } from "../lib/api/client";
import { ApiError } from "../lib/api/types";

describe("StartupPdfApiClient Authentication & Bearer Integration", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("works cleanly without Authorization header when auth is disabled", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: "healthy",
          version: "0.1.0",
          timestamp: new Date().toISOString(),
          engines: {},
        }),
        {
          status: 200,
          headers: new Headers({ "content-type": "application/json" }),
        }
      )
    );

    const client = new StartupPdfApiClient({ baseUrl: "http://localhost:8000/api/v1" });
    expect(client.getAuthToken()).toBeNull();
    await client.getHealth();

    const [, init] = fetchSpy.mock.calls[0];
    const hdrs = init?.headers as Record<string, string>;
    expect(hdrs.Authorization).toBeUndefined();
  });

  it("stores token on login, sends Bearer header on requests & downloads, and clears on logout", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            accessToken: "tok-access-1",
            tokenType: "bearer",
            expiresIn: 3600,
            userId: "u-1",
            email: "user@example.com",
          }),
          { status: 200, headers: new Headers({ "content-type": "application/json" }) }
        )
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ userId: "u-1", email: "user@example.com" }), {
          status: 200,
          headers: new Headers({ "content-type": "application/json" }),
        })
      )
      .mockResolvedValueOnce(
        new Response(new Blob(["%PDF-1.7\n%%EOF"]), {
          status: 200,
          headers: new Headers({ "content-type": "application/pdf" }),
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "logged_out" }), {
          status: 200,
          headers: new Headers({ "content-type": "application/json" }),
        })
      );

    const client = new StartupPdfApiClient({ baseUrl: "http://localhost:8000/api/v1" });
    await client.login({ email: "user@example.com", password: "Password123!" });
    expect(client.getAuthToken()).toBe("tok-access-1");

    const me = await client.getMe();
    expect(me.email).toBe("user@example.com");
    const meHeaders = fetchSpy.mock.calls[1][1]?.headers as Record<string, string>;
    expect(meHeaders.Authorization).toBe("Bearer tok-access-1");

    await client.downloadFile("00000000-0000-0000-0000-000000000001");
    const dlHeaders = fetchSpy.mock.calls[2][1]?.headers as Record<string, string>;
    expect(dlHeaders.Authorization).toBe("Bearer tok-access-1");

    await client.logout();
    expect(client.getAuthToken()).toBeNull();
  });

  const answer = (status: number, body: unknown) =>
    new Response(JSON.stringify(body), {
      status,
      headers: new Headers({ "content-type": "application/json" }),
    });
  const unauthorized = () => answer(401, { code: "UNAUTHORIZED", message: "Token revoked" });
  const session = (accessToken: string) =>
    answer(200, { accessToken, tokenType: "bearer", expiresIn: 3600, userId: "u-1", email: "a@example.com" });
  const newClient = () =>
    new StartupPdfApiClient({ baseUrl: "http://localhost:8000/api/v1", authToken: "old-token" });

  it("surfaces 401 and 403 as non-retryable ApiError", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(unauthorized())
      .mockResolvedValueOnce(unauthorized()) // The one attempt to renew the session
      .mockResolvedValueOnce(answer(403, { code: "FORBIDDEN", message: "Access denied" }));
    const client = newClient();
    const signInNeeded = vi.fn();
    client.onSignInNeeded = signInNeeded;

    await expect(client.getMe()).rejects.toMatchObject({
      name: "ApiError",
      code: "UNAUTHORIZED",
      status: 401,
      retryable: false,
    } satisfies Partial<ApiError>);
    expect(signInNeeded).toHaveBeenCalledTimes(1);
    expect(client.getAuthToken()).toBeNull();

    await expect(client.getMe()).rejects.toMatchObject({
      name: "ApiError",
      code: "FORBIDDEN",
      status: 403,
      retryable: false,
    } satisfies Partial<ApiError>);
  });

  it("renews the session once for requests that fail together, and repeats them", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      if (String(input).endsWith("/auth/refresh")) {
        expect(init?.credentials).toBe("include");
        return session("new-token");
      }
      const { Authorization } = init?.headers as Record<string, string>;
      return Authorization === "Bearer new-token"
        ? answer(200, { userId: "u-1", email: "a@example.com" })
        : unauthorized();
    });
    const client = newClient();
    const found = await Promise.all([client.getMe(), client.getMe()]);
    expect(found.map((me) => me.email)).toEqual(["a@example.com", "a@example.com"]);
    const refreshes = fetchSpy.mock.calls.filter(([url]) => String(url).endsWith("/auth/refresh"));
    expect(refreshes).toHaveLength(1);
  });
});
