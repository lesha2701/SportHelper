import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ContestPage } from "./ContestPage";
import { ContestBanner } from "./ContestBanner";
import { ContestMessages } from "./ContestMessages";
import { contestRequest, getContest, type Contest } from "../../api/contests";
const auth = vi.hoisted(
  () =>
    ({ state: { status: "ready", user: { preferredRole: "player" } } }) as {
      state: unknown;
    },
);
vi.mock("../../context/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("../public/PublicShell", () => ({
  PublicShell: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="public-shell">{children}</div>
  ),
}));
vi.mock("../../api/contests", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../api/contests")>()),
  contestRequest: vi.fn(),
  getContest: vi.fn(),
  currentContest: vi.fn(),
}));
const sample: Contest = {
  id: "11111111-1111-4111-8111-111111111111",
  month: "2026-12-01",
  title: "Новогодний вызов",
  theme: "winter",
  banner_url: null,
  start_date: "2026-12-11",
  end_date: "2027-01-01",
  review_until: "2027-01-03T21:00:00Z",
  phase: "active",
  published: true,
  finalized_at: null,
  rules_version: "2026-12-v1",
  prizes: [1, 2, 3].map((place) => ({
    place,
    title: `Приз ${place}`,
    description: "Для всех регионов",
  })),
  leaderboard: [],
  participant_count: 0,
  my_result: null,
  my_award: null,
  can_join: true,
  can_finalize: false,
};
beforeEach(() => {
  vi.clearAllMocks();
  auth.state = { status: "ready", user: { preferredRole: "player" } };
  vi.mocked(getContest).mockResolvedValue(sample);
  vi.mocked(contestRequest).mockResolvedValue([]);
});
afterEach(cleanup);
it("links the holiday banner to the public rules and displays an inclusive December end date", () => {
  render(<ContestBanner contest={sample} />);
  expect(screen.getByRole("link").getAttribute("href")).toBe(
    `/contests/${sample.id}`,
  );
  expect(screen.getByText(/31 декабря 2026/)).toBeTruthy();
});
it("requires explicit rules acceptance and prevents duplicate enrollment while pending", async () => {
  let resolve!: (c: Contest) => void;
  const deferred = new Promise<Contest>((r) => {
    resolve = r;
  });
  vi.mocked(contestRequest).mockImplementation((_path, method) =>
    method === "POST" ? deferred : Promise.resolve([]),
  );
  render(<ContestPage id={sample.id} />);
  const button = await screen.findByRole("button", { name: "Участвовать" });
  expect((button as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(button);
  fireEvent.click(button);
  expect(
    vi.mocked(contestRequest).mock.calls.filter((c) => c[1] === "POST"),
  ).toEqual([
    [
      `/api/contests/${sample.id}/join`,
      "POST",
      { accepted: true, rules_version: "2026-12-v1" },
    ],
  ]);
  resolve({
    ...sample,
    my_result: { place: 72, training_count: 2, active_days: 2 },
    can_join: false,
  });
  expect(await screen.findByText("Твоё место: 72")).toBeTruthy();
});
it("guests get a sign-in link that preserves contest destination", async () => {
  auth.state = { status: "guest" };
  render(<ContestPage id={sample.id} />);
  expect(
    (
      await screen.findByRole("link", { name: "Войти и участвовать" })
    ).getAttribute("href"),
  ).toContain(encodeURIComponent(`/contests/${sample.id}`));
  expect(screen.queryByRole("button", { name: "Участвовать" })).toBeNull();
});
it("shows preliminary results during the pause and does not allow entering a closed contest", async () => {
  vi.mocked(getContest).mockResolvedValue({
    ...sample,
    phase: "review",
    can_join: false,
  });
  render(<ContestPage id={sample.id} />);
  expect(
    await screen.findByText("Приём участников этого конкурса завершён."),
  ).toBeTruthy();
  expect(screen.getByText(/С 1-го по 3-е — проверка/)).toBeTruthy();
});
it("only enables receipt confirmation after actual admin delivery", async () => {
  vi.mocked(getContest).mockResolvedValue({
    ...sample,
    phase: "finalized",
    can_join: false,
    my_result: { place: 1, training_count: 5, active_days: 4 },
    my_award: { delivered_at: null, received_at: null, public_note: "" },
  });
  const view = render(<ContestPage id={sample.id} />);
  await screen.findByText("Ты в тройке победителей!");
  expect(
    screen.queryByRole("button", { name: "Подтверждаю получение приза" }),
  ).toBeNull();
  view.unmount();
  vi.mocked(getContest).mockResolvedValue({
    ...sample,
    phase: "finalized",
    can_join: false,
    my_award: {
      delivered_at: "2027-01-05T12:00Z",
      received_at: null,
      public_note: "",
    },
  });
  render(<ContestPage id={sample.id} />);
  expect(
    await screen.findByRole("button", { name: "Подтверждаю получение приза" }),
  ).toBeTruthy();
});
it("sends a private winner message and renders text without interpreting HTML", async () => {
  vi.mocked(contestRequest).mockResolvedValue([]);
  render(<ContestMessages path="/api/contests/test/messages" />);
  await waitFor(() => expect(contestRequest).toHaveBeenCalled());
  vi.mocked(contestRequest).mockResolvedValue([
    {
      id: 1,
      from_admin: false,
      body: "<script>hello</script>",
      created_at: "2027-01-05T12:00:00Z",
    },
  ]);
  fireEvent.change(screen.getByRole("textbox"), {
    target: { value: "<script>hello</script>" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Отправить сообщение" }));
  expect(await screen.findByText("<script>hello</script>")).toBeTruthy();
  expect(document.querySelector("script")).toBeNull();
});

it("renders an embedded contest without another public header or duplicate banner CTA", async () => {
  render(<ContestPage id={sample.id} embedded />);
  await screen.findByRole("heading", {
    name: "Твой прогресс — твой шанс на приз",
  });
  expect(screen.queryByTestId("public-shell")).toBeNull();
  expect(screen.queryByRole("link", { name: /Ежемесячный вызов/ })).toBeNull();
  expect(screen.queryByText("Рейтинг и призы")).toBeNull();
  expect(screen.getByRole("link", { name: /Назад/ }).getAttribute("href")).toBe(
    "/",
  );
});
it("the standalone public page also has no link or button leading to itself", async () => {
  render(<ContestPage id={sample.id} />);
  await screen.findByRole("heading", {
    name: "Твой прогресс — твой шанс на приз",
  });
  expect(screen.getByTestId("public-shell")).toBeTruthy();
  expect(screen.queryByText("Рейтинг и призы")).toBeNull();
});
