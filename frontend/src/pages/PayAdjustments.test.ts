import { describe, expect, it } from "vitest";
import { parseLines } from "./PayAdjustments";

describe("parseLines", () => {
  it("reads one code and amount per line, with any separator, and skips blank lines", () => {
    expect(parseLines("emp-010 5000\n\nEMP-011,1200\n EMP-012\t300 ")).toEqual([
      { employee_code: "EMP-010", amount: 5000 }, { employee_code: "EMP-011", amount: 1200 }, { employee_code: "EMP-012", amount: 300 }]);
  });
  it("leaves a missing amount as NaN so the form refuses it", () => {
    expect(Number.isNaN(parseLines("EMP-010")[0].amount)).toBe(true);
  });
  it("reads thousands commas as part of the amount, never as a cut", () => {
    expect(parseLines("EMP-010 5,000\nEMP-011,1,00,000\nEMP-012; 12,500")).toEqual([
      { employee_code: "EMP-010", amount: 5000 }, { employee_code: "EMP-011", amount: 100000 }, { employee_code: "EMP-012", amount: 12500 }]);
  });
  it("refuses extra tokens and decimals instead of guessing", () => {
    for (const l of ["EMP-010 5 000", "EMP-010 5000 extra", "EMP-010 50.5", "EMP-010 5000 BDT"]) expect(Number.isNaN(parseLines(l)[0].amount)).toBe(true);
  });
});
