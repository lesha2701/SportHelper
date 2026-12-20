import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { CoachIncomeCalculator } from "./ForCoachesPage";

afterEach(cleanup);
const amount = () =>
  screen
    .getByLabelText("Сумма после комиссии")
    .textContent?.replace(/[\s\u00a0\u202f]/g, "");
it("recalculates the trainer's share for the selected price, weekly load and working weeks", () => {
  render(<CoachIncomeCalculator />);
  expect(amount()).toBe("64000₽");
  fireEvent.change(screen.getByLabelText("Стоимость занятия, ₽"), {
    target: { value: "1500" },
  });
  fireEvent.change(screen.getByLabelText("Занятий в неделю"), {
    target: { value: "3" },
  });
  fireEvent.change(screen.getByLabelText("Рабочих недель в месяце"), {
    target: { value: "5" },
  });
  expect(amount()).toBe("18000₽");
});
it("allows a zero workload without implying a minimum guaranteed income", () => {
  render(<CoachIncomeCalculator />);
  fireEvent.change(screen.getByLabelText("Занятий в неделю"), {
    target: { value: "0" },
  });
  expect(amount()).toBe("0₽");
});
it("does not show a financial result for empty, negative, fractional or excessive inputs", () => {
  render(<CoachIncomeCalculator />);
  for (const value of ["", "-1", "1.5", "100001"]) {
    fireEvent.change(screen.getByLabelText("Стоимость занятия, ₽"), {
      target: { value },
    });
    expect(screen.queryByLabelText("Сумма после комиссии")).toBeNull();
  }
  fireEvent.change(screen.getByLabelText("Стоимость занятия, ₽"), {
    target: { value: "2000" },
  });
  fireEvent.change(screen.getByLabelText("Занятий в неделю"), {
    target: { value: "71" },
  });
  expect(screen.queryByLabelText("Сумма после комиссии")).toBeNull();
  fireEvent.change(screen.getByLabelText("Занятий в неделю"), {
    target: { value: "10" },
  });
  expect(amount()).toBe("64000₽");
});
