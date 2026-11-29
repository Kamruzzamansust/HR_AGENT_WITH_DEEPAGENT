import { describe, expect, it } from "vitest";
import { actionRequests, parseSSE } from "./sse";

describe("parseSSE", () => {
  it("returns complete events and keeps the unfinished tail", () => {
    const { events, rest } = parseSSE('event: token\ndata: {"text":"Hel"}\n\nevent: token\ndata: {"text":"lo"}\n\nevent: do');
    expect(events).toEqual([{ event: "token", data: { text: "Hel" } }, { event: "token", data: { text: "lo" } }]);
    expect(rest).toBe("event: do");
  });

  it("joins a split buffer into the same events", () => {
    const first = parseSSE('event: token\ndata: {"te');
    expect(first.events).toEqual([]);
    const second = parseSSE(first.rest + 'xt":"x"}\n\nevent: done\ndata: {}\n\n');
    expect(second.events.map((e) => e.event)).toEqual(["token", "done"]);
    expect(second.rest).toBe("");
  });

  it("handles CRLF and skips a malformed event", () => {
    const { events } = parseSSE('event: token\r\ndata: {bad\r\n\r\nevent: done\r\ndata: {}\r\n\r\n');
    expect(events).toEqual([{ event: "done", data: {} }]);
  });
});

describe("actionRequests", () => {
  it("reads the actions a person must confirm", () => {
    const got = actionRequests([{ action_requests: [{ name: "submit_leave_request", args: { days: 2 }, description: "Submit leave" }], review_configs: [] }]);
    expect(got).toEqual([{ name: "submit_leave_request", args: { days: 2 }, description: "Submit leave" }]);
  });

  it("ignores payloads it does not understand", () => {
    expect(actionRequests([null, "x", {}, { action_requests: [{ args: {} }] }])).toEqual([]);
  });
});
