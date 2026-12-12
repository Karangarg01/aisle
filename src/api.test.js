import { afterEach, describe, expect, it, vi } from "vitest";
import { date, istInput, money, request } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

const reply = (status, body) =>
  vi.fn().mockResolvedValue({
    status,
    ok: status < 400,
    json: async () => body,
  });

describe("formatting", () => {
  it("shows rupees with Indian digit grouping", () => {
    expect(money(125000.5)).toBe("₹1,25,000.5");
  });

  it("shows times in IST whatever the browser's time zone", () => {
    expect(date("2099-03-10T14:30:00Z")).toMatch(/8:00\s?pm IST$/i);
    expect(istInput("2099-03-10T14:30:00Z")).toBe("2099-03-10T20:00");
  });
});

describe("request", () => {
  it("sends the stored bearer token", async () => {
    sessionStorage.setItem("session", JSON.stringify({ token: "abc" }));
    const fetch = reply(200, []);
    vi.stubGlobal("fetch", fetch);
    await request("events");
    expect(fetch.mock.calls[0][1].headers.Authorization).toBe("Bearer abc");
  });

  it("turns API validation errors into one readable message", async () => {
    const detail = [{ loc: ["body", "tickets"], msg: "must be at least 1" }];
    vi.stubGlobal("fetch", reply(422, { detail }));
    await expect(request("events/1/book", "POST", {})).rejects.toThrow(
      "tickets — must be at least 1",
    );
  });

  it("returns nothing for an empty 204 response", async () => {
    vi.stubGlobal("fetch", reply(204));
    expect(await request("auth/logout", "POST")).toBeUndefined();
  });
});

it("sends a retry key only for the specified request", async () => {
  const fetch = reply(201, {id: 1});
  vi.stubGlobal("fetch", fetch);
  await request("events/1/book", "POST", {tickets: 1}, undefined, "first-order");
  await request("events");
  expect(fetch.mock.calls[0][1].headers["Idempotency-Key"]).toBe("first-order");
  expect(fetch.mock.calls[1][1].headers["Idempotency-Key"]).toBeUndefined();
});
