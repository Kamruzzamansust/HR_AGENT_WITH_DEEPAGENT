import { describe, expect, it } from "vitest";
import { nomineeProblem, planTerms } from "./BenefitsPage";

const n = (name: string, share: number, relation = "Spouse") => ({ name, relation, share });

describe("nomineeProblem", () => {
  it("accepts 1 to 5 named nominees whose shares add up to 100", () => {
    expect(nomineeProblem([n("Rina Test", 100)])).toBeNull();
    expect(nomineeProblem([n("Rina Test", 60), n("Tuhin Test", 40, "Son")])).toBeNull();
  });
  it("refuses no nominees and more than five", () => {
    expect(nomineeProblem([])).toMatch(/1 to 5/);
    expect(nomineeProblem(Array.from({ length: 6 }, (_, i) => n(`Person ${i}`, i ? 16 : 20)))).toMatch(/1 to 5/);
  });
  it("refuses shares that do not add up to 100 and says the total", () => {
    expect(nomineeProblem([n("Rina Test", 50), n("Tuhin Test", 40)])).toBe("The shares add up to 90, not 100.");
  });
  it("refuses a blank name or relation and a share that is not a whole number from 1 to 100", () => {
    for (const bad of [[n(" ", 100)], [n("Rina Test", 100, "")], [n("Rina Test", 99.5), n("Tuhin Test", 0.5)], [n("Rina Test", 0), n("Tuhin Test", 100)]])
      expect(nomineeProblem(bad)).toMatch(/whole-number share/);
  });
});

describe("planTerms", () => {
  const plan = { id: 1, name: "Test plan", description: "", active: true };
  it("shows the allowance, the employee share or that the company pays", () => {
    expect(planTerms({ ...plan, kind: "allowance", employee_share: 0, allowance: 1500 })).toMatch(/allowance/);
    expect(planTerms({ ...plan, kind: "health", employee_share: 300, allowance: 0 })).toMatch(/per person covered/);
    expect(planTerms({ ...plan, kind: "life", employee_share: 0, allowance: 0 })).toBe("The company pays");
  });
});
