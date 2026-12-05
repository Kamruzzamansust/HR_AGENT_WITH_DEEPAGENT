import { describe, expect, it } from "vitest";
import { barPath, chartValue, clip, labelIndices, lineSegments, nearestIndex, niceTicks, scaleLinear, tickLabel, toPoints, zeroDomain } from "./chart";

describe("niceTicks", () => {
  it("covers the data with round steps", () => {
    expect(niceTicks(0, 87)).toEqual([0, 25, 50, 75, 100]);
    expect(niceTicks(0, 9)).toEqual([0, 2.5, 5, 7.5, 10]);
    expect(niceTicks(12, 48)).toEqual([10, 20, 30, 40, 50]);
  });
  it("gives a usable axis for a flat or empty series", () => {
    expect(niceTicks(0, 0)).toEqual([0, 1]);
    expect(niceTicks(40, 40)[0]).toBe(0);
    expect(niceTicks(40, 40).at(-1)).toBeGreaterThanOrEqual(40);
  });
});

describe("zeroDomain", () => {
  it("starts bars at zero and ignores hidden values", () => {
    expect(zeroDomain([5, null, 18]).domain).toEqual([0, 20]);
    expect(zeroDomain([-3, 7]).domain[0]).toBeLessThan(0);
    expect(zeroDomain([null]).domain).toEqual([0, 1]);
  });
});

describe("scaleLinear", () => {
  it("maps the domain onto the range, inverted for a y axis", () => {
    const x = scaleLinear([0, 100], [50, 250]);
    expect(x(0)).toBe(50);
    expect(x(50)).toBe(150);
    const y = scaleLinear([0, 10], [200, 0]);
    expect(y(10)).toBe(0);
    expect(scaleLinear([3, 3], [10, 90])(3)).toBe(10);
  });
});

describe("tickLabel", () => {
  it("prints in full under 10,000 and compact above", () => {
    expect(tickLabel(0)).toBe("0");
    expect(tickLabel(2500)).toBe("2,500");
    expect(tickLabel(25000)).toBe("25K");
    expect(tickLabel(3_400_000)).toBe("3.4M");
  });
});

describe("chart values", () => {
  it("keeps hidden (null or non-number) values as null, never 0", () => {
    expect(chartValue(0)).toBe(0);
    expect(chartValue(null)).toBeNull();
    expect(chartValue("12")).toBeNull();
    expect(toPoints([["Sales", 12], ["Legal", null]])).toEqual([{ label: "Sales", value: 12 }, { label: "Legal", value: null }]);
  });
});

describe("lineSegments", () => {
  it("breaks the line at hidden values", () => {
    const segs = lineSegments([1, 2, null, 4, 5], (i) => i * 10, (v) => v);
    expect(segs).toEqual(["M0,1 L10,2", "M30,4 L40,5"]);
    expect(lineSegments([null, null], (i) => i, (v) => v)).toEqual([]);
  });
});

describe("barPath", () => {
  it("draws nothing for a zero bar and rounds only the data end", () => {
    expect(barPath(10, 10, 0, 20)).toBe("");
    const p = barPath(0, 100, 0, 20);
    expect(p.startsWith("M0,0 H96 A4,4 0 0 1 100,4")).toBe(true);
    expect(p.endsWith("H0 Z")).toBe(true);
    expect(barPath(100, 50, 0, 20)).toContain("A4,4 0 0 0 50,4");
  });
});

describe("axis labels and hover", () => {
  it("keeps the first and last label and thins the rest", () => {
    expect(labelIndices(4, 6)).toEqual([0, 1, 2, 3]);
    expect(labelIndices(24, 5)).toEqual([0, 6, 12, 17, 23]);
    expect(labelIndices(0, 5)).toEqual([]);
  });
  it("snaps the pointer to the nearest point, within bounds", () => {
    expect(nearestIndex(48, 10, 48, 20)).toBe(0);
    expect(nearestIndex(79, 10, 48, 20)).toBe(2);
    expect(nearestIndex(9999, 10, 48, 20)).toBe(9);
    expect(nearestIndex(0, 10, 48, 20)).toBe(0);
  });
  it("clips long labels with an ellipsis", () => {
    expect(clip("Human resources", 8)).toBe("Human r…");
    expect(clip("Sales", 8)).toBe("Sales");
  });
});
