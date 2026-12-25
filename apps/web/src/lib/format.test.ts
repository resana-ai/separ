import { describe, expect, it } from "vitest";
import { clauseText } from "./format";

describe("clauseText", () => {
  it("does not repeat the label the clause starts with", () => {
    expect(clauseText("ماده ۲", "ماده ۲ - مدت دوره شش ماه است.")).toBe("مدت دوره شش ماه است.");
  });
  it("keeps other text, and a clause that is only its label", () => {
    expect(clauseText("جمله ۱", "قرارداد کار")).toBe("قرارداد کار");
    expect(clauseText("ماده ۲", "ماده ۲")).toBe("ماده ۲");
  });
});
