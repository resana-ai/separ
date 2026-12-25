import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { ComparisonRegion } from "./comparison-region";

it.each(["ltr", "rtl"] as const)("reveals keyboard focus while preserving the focus target in %s tables", async (dir) => {
  const user = userEvent.setup();
  render(
    <div dir={dir}>
      <ComparisonRegion label="Compare">
        <table>
          <tbody>
            <tr>
              <td><a href="/first">First</a></td>
              <td><a href="/second">Second</a></td>
            </tr>
          </tbody>
        </table>
      </ComparisonRegion>
    </div>,
  );
  const region = screen.getByRole("region", { name: "Compare" });
  const first = screen.getByRole("link", { name: "First" });
  const second = screen.getByRole("link", { name: "Second" });
  const reveal = vi.fn();
  region.scrollIntoView = first.scrollIntoView = second.scrollIntoView = reveal;
  await user.tab();
  expect(region).toHaveFocus();
  expect(reveal).not.toHaveBeenCalled();
  await user.tab();
  expect(first).toHaveFocus();
  expect(reveal).toHaveBeenCalledWith({ block: "nearest", inline: "nearest", behavior: "instant" });
  await user.tab();
  expect(second).toHaveFocus();
  await user.tab({ shift: true });
  expect(first).toHaveFocus();
  expect(reveal).toHaveBeenCalledTimes(3);
});

it("does not move the table when a pointer focuses a link", () => {
  render(<ComparisonRegion label="Compare"><a href="/choice">Choice</a></ComparisonRegion>);
  const link = screen.getByRole("link");
  link.scrollIntoView = vi.fn();
  vi.spyOn(link, "matches").mockReturnValue(false);
  link.focus();
  expect(link).toHaveFocus();
  expect(link.scrollIntoView).not.toHaveBeenCalled();
});
