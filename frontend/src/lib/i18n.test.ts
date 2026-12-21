import { describe, expect, it } from "vitest";
import { dictionaries, translate } from "./i18n";

describe("i18n", () => {
  const enKeys = Object.keys(dictionaries.en).sort();
  it("hi and mr have every English key", () => {
    expect(Object.keys(dictionaries.hi).sort()).toEqual(enKeys);
    expect(Object.keys(dictionaries.mr).sort()).toEqual(enKeys);
  });
  it("no empty strings", () => {
    for (const l of ["en", "hi", "mr"] as const) for (const k of enKeys) expect(dictionaries[l][k as keyof typeof dictionaries.en].length).toBeGreaterThan(0);
  });
  it("translates", () => {
    expect(translate("hi", "go")).not.toBe(translate("en", "go"));
    expect(translate("en", "go")).toBe("GO");
  });
});
