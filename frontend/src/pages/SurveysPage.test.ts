import { describe, expect, it } from "vitest";
import type { SurveyQuestion } from "../types";
import { answersProblem, buildAnswers, surveyProblem } from "./SurveysPage";

const qs: SurveyQuestion[] = [
  { key: "q1", kind: "rating", text: "I know what is expected of me" },
  { key: "q2", kind: "enps", text: "Would you recommend working here?" },
  { key: "q3", kind: "comment", text: "Anything else?" },
];

describe("answersProblem", () => {
  it("needs every rating (1-5) and eNPS (0-10) answer, but no comment", () => {
    expect(answersProblem(qs, { q1: 4, q2: 0 })).toBeNull();
    expect(answersProblem(qs, { q1: 4 })).toMatch(/recommend/);
    expect(answersProblem(qs, { q1: 0, q2: 9 })).toMatch(/expected/);
    expect(answersProblem(qs, { q1: 5, q2: 11 })).toMatch(/recommend/);
    expect(answersProblem(qs, { q1: 3.5, q2: 9 })).toMatch(/expected/);
  });
  it("refuses a comment over 500 characters", () => {
    expect(answersProblem(qs, { q1: 4, q2: 9, q3: "x".repeat(501) })).toMatch(/500/);
  });
});

describe("buildAnswers", () => {
  it("keeps the scores and only comments that say something, trimmed", () => {
    expect(buildAnswers(qs, { q1: 4, q2: 9, q3: "  More training please " })).toEqual({ q1: 4, q2: 9, q3: "More training please" });
    expect(buildAnswers(qs, { q1: 4, q2: 9, q3: "   " })).toEqual({ q1: 4, q2: 9 });
  });
});

describe("surveyProblem", () => {
  const q = (kind: "rating" | "enps" | "comment", text = "A fair question") => ({ kind, text });
  it("accepts 1 to 20 questions with at least one score", () => {
    expect(surveyProblem([q("rating"), q("comment")])).toBeNull();
    expect(surveyProblem([])).toMatch(/1 to 20/);
    expect(surveyProblem(Array.from({ length: 21 }, () => q("rating")))).toMatch(/1 to 20/);
  });
  it("refuses comment-only surveys and questions shorter than 5 characters", () => {
    expect(surveyProblem([q("comment")])).toMatch(/rating or eNPS/);
    expect(surveyProblem([q("rating", " ok ")])).toMatch(/5 to 200/);
  });
});
