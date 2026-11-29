import { expect, it } from "vitest";
import { toChatMessages } from "./history";

it("shows human and ai messages in order and drops other roles", () => {
  expect(toChatMessages([{ role: "human", content: "who are you" }, { role: "tool", content: "x" }, { role: "ai", content: "I am the HR assistant" }])).toEqual([
    { role: "user", content: "who are you" },
    { role: "assistant", content: "I am the HR assistant" },
  ]);
});
