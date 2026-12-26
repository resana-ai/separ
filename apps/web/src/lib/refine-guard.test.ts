import { describe, expect, it } from "vitest";
import { keepsFacts } from "./refine-guard";

const text = "طبق «حقوق ماهانه ۲۵٬۰۰۰٬۰۰۰ تومان» و ماده ۲۱ قانون کار، درخواست دارم رقم به ۳۰٬۰۰۰٬۰۰۰ تومان برسد.";

describe("a reworded letter", () => {
  it("may change its words, but not amounts, quotations or articles", () => {
    expect(keepsFacts(text, text.replace("درخواست دارم رقم", "خواهش می‌کنم رقم"))).toBe(true);
    expect(keepsFacts(text, text.replace("۳۰٬۰۰۰٬۰۰۰", "30,000,000"))).toBe(true);
    expect(keepsFacts(text, text.replace("۳۰٬۰۰۰٬۰۰۰", "۳۵٬۰۰۰٬۰۰۰"))).toBe(false);
    expect(keepsFacts(text, text.replace("ماده ۲۱ قانون کار", "ماده ۲۱"))).toBe(false);
    expect(keepsFacts(text, text.replace("حقوق ماهانه", "دستمزد هر ماه"))).toBe(false);
    expect(keepsFacts(text, `${text} تا ۵ روز`)).toBe(false);
  });
  it("works for an English text", () => {
    expect(keepsFacts("I ask for 300 million.", "Could we agree on 300 million?")).toBe(true);
    expect(keepsFacts("I ask for 300 million.", "I ask for more.")).toBe(false);
  });
});
