import { describe, expect, it } from "vitest";
import { inMumbaiBox, pointAt, type LatLng } from "./geoRoute";

describe("geoRoute", () => {
  const line: LatLng[] = [[19.0, 72.8], [19.0, 72.9]];
  it("interpolates", () => {
    expect(pointAt(line, 0)).toEqual([19.0, 72.8]);
    expect(pointAt(line, 1)).toEqual([19.0, 72.9]);
    expect(pointAt(line, 0.5)[1]).toBeCloseTo(72.85, 3);
  });
  it("handles empty and bbox", () => {
    expect(pointAt([], 0.5)).toHaveLength(2);
    expect(inMumbaiBox(19.07, 72.88)).toBe(true);
    expect(inMumbaiBox(28.6, 77.2)).toBe(false);
  });
});
