import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./api/client";
import * as authApi from "./api/auth";
import type { User } from "./types/user";
import App from "./App";
import { ThemeProvider } from "./context/ThemeContext";

vi.mock("./api/auth");
vi.mock("./api/coachListings", () => ({ listListings: vi.fn(() => Promise.resolve([])) }));
// The signed-in app has its own tests; here only the routing decision matters.
vi.mock("./Workspace", () => ({
  Workspace: ({ contestPath }: { contestPath?: string | null }) => <div>SIGNED-IN APP {window.location.pathname + window.location.search}{contestPath && <span>WORKSPACE CONTEST {contestPath}</span>}</div>,
}));
vi.mock("./components/coaches/CoachMarketplaceScreen", () => ({
  CoachMarketplaceScreen: (props: { guest?: boolean; initialListingId?: string | null }) => (
    <div>CATALOGUE guest={String(props.guest)} listing={props.initialListingId ?? "-"}</div>
  ),
}));

vi.mock("./components/contests/ContestPage", () => ({ ContestPage: ({ id }: { id?: string }) => <div>PUBLIC CONTEST {id ?? "current"}</div> }));

const api = vi.mocked(authApi);
const alice = { id: "u1", firstName: "Алиса", email: "alice@example.com", telegramLinked: false } as User;

function open(path: string) {
  window.history.replaceState(null, "", path);
  return render(
    <ThemeProvider>
      <App />
    </ThemeProvider>,
  );
}
const here = () => window.location.pathname + window.location.search;

function asGuest() {
  api.fetchMe.mockRejectedValue(new ApiError(401, "unauthorized", "authentication required"));
}
function asUser() {
  api.fetchMe.mockResolvedValue({ user: alice, csrfToken: "csrf" });
}

beforeEach(() => vi.clearAllMocks());
afterEach(cleanup);

it("opens the app immediately for a new account without an obligatory welcome dialog", async () => {
  api.fetchMe.mockResolvedValue({ user: { ...alice, completedOnboardingVersion: 0, currentOnboardingVersion: 1 }, csrfToken: "csrf" });
  open("/");
  expect(await screen.findByText(/SIGNED-IN APP/)).toBeTruthy();
  expect(screen.queryByRole("dialog")).toBeNull();
});

describe("a visitor without an account", () => {
  beforeEach(asGuest);

  it("opens the coach advertising page with registration preselected for the coach role", async () => {
    open("/for-coaches");
    expect(await screen.findByRole("heading", { level: 1, name: /Ваш опыт/ })).toBeTruthy();
    for (const link of screen.getAllByRole("link", { name: /Стать тренером/ })) {
      expect(link.getAttribute("href")).toBe("/register?role=coach");
    }
    expect(screen.getByRole("link", { name: "Войти" }).getAttribute("href")).toBe("/login?next=%2Ffor-coaches");
  });

  it("sees a real home page, not a login wall", async () => {
    open("/");

    expect(await screen.findByRole("heading", { level: 1, name: /Хватит ждать — тренируйся у лучших/i })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Найти тренера" }).getAttribute("href")).toBe("/coaches");
    expect(screen.getByRole("link", { name: "Создать аккаунт" }).getAttribute("href")).toBe("/register");
    const header = within(screen.getByRole("banner"));
    expect(header.getByRole("link", { name: "Войти" }).getAttribute("href")).toBe("/login");
    expect(header.getAllByRole("link")).toHaveLength(2);
  });

  it("can open the coach catalogue", async () => {
    open("/coaches?listing=L7");

    expect(await screen.findByText("CATALOGUE guest=true listing=L7")).toBeTruthy();
  });

  it("keeps the advertising selection intent through sign-in", async () => {
    open("/?match=1");
    await waitFor(() => expect(here()).toBe("/login?next=%2F%3Fmatch%3D1"));
  });

  it("can read every legal document at its own address", async () => {
    const expected: Record<string, RegExp> = {
      "/terms": /Пользовательское соглашение/,
      "/coach-offer": /Оферта для тренеров/,
      "/service-terms": /Типовые условия/,
      "/privacy": /Политика обработки персональных данных/,
      "/consent-player": /Согласие спортсмена/,
      "/consent-coach": /Согласие тренера на обработку персональных данных$/,
      "/consent-coach-dissemination": /разрешённых для распространения/,
    };
    for (const [path, title] of Object.entries(expected)) {
      open(path);
      expect(await screen.findByRole("heading", { level: 1, name: title })).toBeTruthy();
      cleanup();
    }
  });

  it("shows the operator's details and links only the agreement and the policy in the footer", async () => {
    open("/terms");
    await screen.findByRole("heading", { level: 1 });

    const footer = document.querySelector("footer") as HTMLElement;
    expect(footer.textContent).toContain(`© ${new Date().getFullYear()} SportArenaGlobal`);
    expect(Array.from(footer.querySelectorAll("a")).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Пользовательское соглашение", "/terms"],
      ["Политика обработки персональных данных", "/privacy"],
      ["perekrestov_bus@mail.ru", "mailto:perekrestov_bus@mail.ru"],
    ]);
    for (const line of ["ИП Перекрестов Вячеслав Дмитриевич", "ИНН: 770373336381", "ОГРН: 326774600747726", "Для связи по вопросам рекламы:"]) {
      expect(footer.textContent).toContain(line);
    }
  });

  it("is sent to sign in — and brought back — when opening a link meant for the app", async () => {
    open("/?invite=abc");

    await waitFor(() => expect(here()).toBe("/login?next=%2F%3Finvite%3Dabc"));
    expect(await screen.findByRole("heading", { name: "Вход" })).toBeTruthy();
  });

  it("a notification deep link survives sign-in too", async () => {
    open("/?open=booking_requested&id=77");

    await waitFor(() => expect(here()).toContain("/login?next="));
    expect(decodeURIComponent(here())).toContain("/?open=booking_requested&id=77");
  });

  it("an unknown address displays a not-found page", async () => {
    open("/no-such-page");

    expect(await screen.findByRole("heading", { level: 1, name: "Эта страница не найдена" })).toBeTruthy();
    expect(here()).toBe("/no-such-page");
  });

  it("serves the sign-up, sign-in and recovery pages", async () => {
    for (const [path, title] of [
      ["/login", "Вход"],
      ["/register", "Создать аккаунт"],
      ["/forgot-password", "Забыли пароль?"],
      ["/password-changed", "Пароль изменён"],
    ] as const) {
      open(path);
      expect(await screen.findByRole("heading", { level: 1, name: title })).toBeTruthy();
      cleanup();
    }
  });
});

describe("a signed-in user", () => {
  beforeEach(asUser);

  it("can read the coach page and return to the existing account", async () => {
    open("/for-coaches");
    expect(await screen.findByRole("heading", { level: 1, name: /Ваш опыт/ })).toBeTruthy();
    expect((await screen.findAllByRole("link", { name: "Открыть личный кабинет" })).every(link => link.getAttribute("href") === "/")).toBe(true);
  });

  it("lands in the app", async () => {
    open("/");

    expect(await screen.findByText(/SIGNED-IN APP/)).toBeTruthy();
  });

  it("is not shown the sign-in page again: they continue where they were headed", async () => {
    open("/login?next=%2F%3Fbook%3D42");

    await waitFor(() => expect(here()).toBe("/?book=42"));
    expect(await screen.findByText(/SIGNED-IN APP/)).toBeTruthy();
  });

  it("is not tricked into leaving the site by a crafted next=", async () => {
    open("/login?next=https%3A%2F%2Fevil.example");

    await waitFor(() => expect(here()).toBe("/"));
  });

  it("opens a shared catalogue link inside the app, so booking works", async () => {
    open("/coaches?listing=L9&junk=1");

    await waitFor(() => expect(here()).toBe("/?listing=L9"));
    expect(await screen.findByText(/SIGNED-IN APP/)).toBeTruthy();
  });

  it("preserves a selection request opened from the athlete advertising page", async () => {
    open("/coaches?match=1");
    await waitFor(() => expect(here()).toBe("/?match=1"));
    expect(await screen.findByText(/SIGNED-IN APP/)).toBeTruthy();
  });

  it("email links work for them as well", async () => {
    api.inspectVerification.mockResolvedValue({ valid: true, email: "a***e@example.com", firstName: "Алиса" });
    open("/verify-email?token=t1");

    expect(await screen.findByText("Подтвердите email")).toBeTruthy();
  });
});

describe("when the server cannot be reached", () => {
  it("keeps the advertising page readable when session checking fails", async () => {
    api.fetchMe.mockRejectedValue(new ApiError(0, "network_error", "Нет связи"));
    open("/for-coaches");
    expect(await screen.findByRole("heading", { level: 1, name: /Ваш опыт/ })).toBeTruthy();
    expect(screen.queryByText("Нет связи с сервером")).toBeNull();
  });

  it("says so and offers to retry", async () => {
    api.fetchMe.mockRejectedValue(new ApiError(0, "network_error", "Не удалось связаться с сервером"));

    open("/");

    expect(await screen.findByText("Нет связи с сервером")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Повторить" })).toBeTruthy();
  });
});

describe("the administration panel route", () => {
  beforeEach(() => {
    vi.doMock("./components/admin/AdminApp", () => ({ default: () => <div>ADMIN PANEL</div> }));
  });

  it("sends a visitor without an account to the home page", async () => {
    asGuest();
    open("/admin");

    expect(await screen.findByRole("heading", { level: 1, name: /Хватит ждать — тренируйся у лучших/i })).toBeTruthy();
    expect(here()).toBe("/");
    expect(screen.queryByText("Такой страницы нет")).toBeNull();
    expect(screen.queryByText("ADMIN PANEL")).toBeNull();
  });

  it("sends an ordinary signed-in user to the home page, even from deep inside /admin", async () => {
    asUser();
    open("/admin/users");

    expect(await screen.findByText(/SIGNED-IN APP/)).toBeTruthy();
    expect(here()).toBe("/");
    expect(screen.queryByText("Такой страницы нет")).toBeNull();
    expect(screen.queryByText("ADMIN PANEL")).toBeNull();
  });

  it("is not unlocked by anything in the URL", async () => {
    asUser();
    open("/admin?isAdmin=true&admin=1");

    expect(await screen.findByText(/SIGNED-IN APP/)).toBeTruthy();
    expect(screen.queryByText("ADMIN PANEL")).toBeNull();
  });

  it("opens for an account the server marks as an administrator", async () => {
    api.fetchMe.mockResolvedValue({ user: { ...alice, isAdmin: true }, csrfToken: "csrf" });
    open("/admin");

    expect(await screen.findByText("ADMIN PANEL")).toBeTruthy();
  });
});

describe("an unknown address for a signed-in user", () => {
  it("shows a not-found page and keeps the address", async () => {
    asUser();
    open("/no-such-page");

    expect(await screen.findByRole("heading", { name: "Эта страница не найдена" })).toBeTruthy();
    expect(here()).toBe("/no-such-page");
  });
});


it("keeps signed-in contest routes inside the workspace navigation", async () => {
  asUser();
  const path = "/contests/11111111-1111-4111-8111-111111111111";
  open(path);
  expect(await screen.findByText(`WORKSPACE CONTEST ${path}`)).toBeTruthy();
  expect(screen.queryByText(/PUBLIC CONTEST/)).toBeNull();
});
it("opens the public contest without the workspace for guests", async () => {
  asGuest();
  open("/contests");
  expect(await screen.findByText("PUBLIC CONTEST current")).toBeTruthy();
  expect(screen.queryByText(/SIGNED-IN APP/)).toBeNull();
});
