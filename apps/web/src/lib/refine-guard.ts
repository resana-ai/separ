const westernDigits = (text: string) =>
  text.replace(/[۰-۹٠-٩]/g, (digit) => String(digit.charCodeAt(0) & 0xf)).replace(/(?<=\d)[٬,](?=\d)/g, "");

/** The figures of a text, whatever digits they are written in. */
const figures = (text: string) => (westernDigits(text).match(/\d+(?:[./٫]\d+)*/g) ?? []).sort();

const flat = (text: string) => westernDigits(text).replace(/[\s\u200c]+/g, " ");

/** Quoted words, and references such as «ماده ۲۱ قانون کار». */
const quoted = (text: string) => flat(text).match(/«[^»]*»|(?:ماده|تبصره|بند) \d+(?: (?:قانون|آیین‌نامه|آیین نامه) کار)?/g) ?? [];

/** Whether a reworded text still has the same figures, quotations and references to the law. */
export function keepsFacts(before: string, after: string): boolean {
  if (figures(before).join() !== figures(after).join()) return false;
  const reworded = flat(after);
  return quoted(before).every((part) => reworded.includes(part));
}
