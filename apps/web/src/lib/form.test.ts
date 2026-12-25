import { describe, expect, it } from "vitest";
import { int, latin, pathId, text } from "./form";

const form = (name: string, value: string) => {
  const data = new FormData();
  data.set(name, value);
  return data;
};

describe("reading what people type", () => {
  it("accepts Persian and Arabic digits with separators", () => {
    expect(latin("۲۵٬۰۰۰٬۰۰۰")).toBe("25000000");
    expect(int(form("pay", "٢٥,٠٠٠"), "pay")).toBe(25000);
    expect(int(form("pay", "زیاد"), "pay")).toBeUndefined();
  });
  it("treats blank text as missing", () => expect(text(form("name", "  "), "name")).toBeUndefined());
  it("never lets a form field change an API path", () => {
    expect(pathId(form("id", "a1-b_2"), "id")).toBe("a1-b_2");
    expect(() => pathId(form("id", "../console"), "id")).toThrow();
  });
});
