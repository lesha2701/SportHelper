import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import * as authApi from "../../api/auth";
import { ApiError } from "../../api/client";
import { CONSENTS_BY_ROLE, DOCUMENTS } from "../../legal/documents";
import { RegisterPage } from "./RegisterPage";

vi.mock("../../api/auth", () => ({ register: vi.fn(), verifyEmail: vi.fn(), resendVerification: vi.fn() }));
vi.mock("../../api/sports", () => ({ listSports: async () => ["ОФП", "Теннис"] }));
const { signIn } = vi.hoisted(() => ({ signIn: vi.fn() }));
vi.mock("../../context/AuthContext", () => ({ useAuth: () => ({ signIn }) }));
const api = vi.mocked(authApi);
const PASSWORD = "correct horse battery";
const click = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }));
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const value = (label: string | RegExp) => (screen.getByLabelText(label) as HTMLInputElement).value;
const forward = () => click(/^Далее:/);
const consent = () => screen.getAllByRole("checkbox").forEach(box => fireEvent.click(box));
function start(role: "player" | "coach" = "player", search = "") {
  window.history.replaceState(null, "", `/register${search}`);
  render(<RegisterPage />);
  fireEvent.click(screen.getByRole("radio", { name: role === "coach" ? /Я тренер/ : /Я игрок/ }));
}
function name() { type("Имя", "Алиса"); type("Фамилия", "Иванова"); }
function credentials() { type("Email", "alice@example.com"); type("Пароль", PASSWORD); type("Повторите пароль", PASSWORD); }
function playerReview() { start(); name(); forward(); credentials(); forward(); }
async function coachEvidence() {
  start("coach"); name(); credentials(); forward();
  await screen.findByRole("option", { name: "ОФП" });
  type(/Вид спорта/, "ОФП"); type(/Квалификация/, "Лицензия тренера"); type(/Опыт работы/, "Три года работы");
  type(/О себе/, "Индивидуальные занятия"); forward();
}
function evidence() {
  type("ИНН", "770373336381");
  const file = new File(["%PDF-1.4 fixture"], "license.pdf", { type: "application/pdf" });
  fireEvent.change(screen.getByLabelText("Документы", { exact: true }), { target: { files: [file] } });
  consent();
  return file;
}
async function verifyScreen() { click("Получить код подтверждения"); await screen.findByLabelText("Код из письма"); }
beforeEach(() => {
  vi.clearAllMocks();
  api.register.mockResolvedValue({ email: "alice@example.com" });
  api.verifyEmail.mockResolvedValue({ email: "alice@example.com", session: null });
  api.resendVerification.mockResolvedValue("Отправлено");
});
afterEach(cleanup);

it("selects a role before four steps, and preselects valid invitation roles", () => {
  window.history.replaceState(null, "", "/register"); render(<RegisterPage />);
  expect(screen.getByRole("radiogroup")).toBeTruthy();
  expect(screen.queryByLabelText("Имя")).toBeNull();
  expect(document.querySelector("fieldset")).toBeNull();
  cleanup(); window.history.replaceState(null, "", "/register?role=coach"); render(<RegisterPage />);
  expect(screen.getByText("Шаг 1 из 4")).toBeTruthy();
  expect(screen.getByLabelText("Пароль")).toBeTruthy();
});
it("validates only the current player step and does not send anything early", () => {
  start(); forward();
  expect(screen.getByText("Укажите имя.")).toBeTruthy();
  expect(screen.queryByText(/Введите email полностью/)).toBeNull();
  type("Имя", "Алиса"); forward();
  expect(screen.getByText("Шаг 2 из 4")).toBeTruthy();
  forward();
  expect(screen.getByText(/Введите email полностью/)).toBeTruthy();
  expect(api.register).not.toHaveBeenCalled();
});
it("preserves name and password on backward and forward transitions", () => {
  start(); name(); forward(); credentials();
  click("Назад"); expect(value("Имя")).toBe("Алиса"); expect(value("Фамилия")).toBe("Иванова");
  forward(); expect(value("Email")).toBe("alice@example.com"); expect(value("Пароль")).toBe(PASSWORD);
  expect(value("Повторите пароль")).toBe(PASSWORD);
});
it("retains password rules, confirmation and password-manager hints", () => {
  start(); name(); forward(); credentials();
  expect(screen.getByLabelText("Пароль").getAttribute("autocomplete")).toBe("new-password");
  type("Пароль", "short"); forward(); expect(screen.getByText(/минимум 12/)).toBeTruthy();
  type("Пароль", PASSWORD); type("Повторите пароль", "different passphrase"); forward();
  expect(screen.getByText("Пароли не совпадают.")).toBeTruthy();
});
it("requires explicit consents with legal document links, then sends one correct payload", async () => {
  playerReview();
  expect(screen.getByText("Шаг 3 из 4")).toBeTruthy();
  click("Получить код подтверждения");
  expect(screen.getAllByText("Без этой отметки зарегистрироваться нельзя.")).toHaveLength(2);
  expect(api.register).not.toHaveBeenCalled();
  expect(within(document.querySelector("form")!).getByRole("link", { name: "Пользовательское соглашение" }).getAttribute("href")).toBe("/terms");
  consent(); await verifyScreen();
  expect(screen.getByText("Шаг 4 из 4")).toBeTruthy();
  expect(api.register).toHaveBeenCalledWith(expect.objectContaining({ firstName: "Алиса", lastName: "Иванова", email: "alice@example.com", password: PASSWORD, role: "player", consents: CONSENTS_BY_ROLE.player.map(item => ({ key: item.key, documents: item.documents.map(key => ({ key, version: DOCUMENTS[key].version })) })) }));
});
it("keeps coach experience, optional description, documents, links and consents while stepping back", async () => {
  await coachEvidence(); const file = evidence();
  type(/Ссылки на сведения/, "https://example.com/one\nhttps://example.com/two");
  click("Назад");
  expect(value(/Квалификация/)).toBe("Лицензия тренера"); expect(value(/Опыт работы/)).toBe("Три года работы");
  expect(value(/О себе/)).toBe("Индивидуальные занятия"); forward();
  expect(screen.getByText("license.pdf")).toBeTruthy();
  expect(value("ИНН")).toBe("770373336381");
  expect(value(/Ссылки на сведения/)).toBe("https://example.com/one\nhttps://example.com/two");
  expect((screen.getAllByRole("checkbox") as HTMLInputElement[]).every(box => box.checked)).toBe(true);
  await verifyScreen();
  expect(api.register).toHaveBeenCalledWith(expect.objectContaining({ role: "coach", coachDocuments: [file], coachDetails: expect.objectContaining({ sport: "ОФП", qualification: "Лицензия тренера", links: ["https://example.com/one", "https://example.com/two"], self_employed_confirmed: true }) }));
});
it("blocks incomplete coach qualification on step two and proof on step three", async () => {
  start("coach"); name(); credentials(); forward(); forward();
  expect(screen.getByText("Укажите квалификацию.")).toBeTruthy();
  expect(screen.getByText("Расскажите об опыте работы.")).toBeTruthy();
  expect(api.register).not.toHaveBeenCalled();
  await screen.findByRole("option", { name: "ОФП" });
  type(/Вид спорта/, "ОФП"); type(/Квалификация/, "КМС"); type(/Опыт работы/, "Три года"); forward();
  click("Получить код подтверждения");
  expect(screen.getByText(/Укажите ИНН физического лица/)).toBeTruthy();
  expect(screen.getByText("Приложите документ о квалификации.")).toBeTruthy();
  expect(screen.getByText("Подтвердите статус самозанятого.")).toBeTruthy();
});
it("rejects oversize files and invalid links without sending a coach registration", async () => {
  await coachEvidence(); evidence();
  const large = new File(["pdf"], "large.pdf"); Object.defineProperty(large, "size", { value: 11 * 1024 * 1024 });
  fireEvent.change(screen.getByLabelText("Документы", { exact: true }), { target: { files: [large] } });
  type(/Ссылки на сведения/, "http://example.com"); click("Получить код подтверждения");
  expect(screen.getByText(/трёх непустых файлов/)).toBeTruthy();
  expect(screen.getByText(/не более пяти ссылок/)).toBeTruthy();
  expect(api.register).not.toHaveBeenCalled();
});
it("does not ask for password again and confirms by code with email", async () => {
  playerReview(); consent(); await verifyScreen();
  expect(screen.queryByLabelText("Пароль")).toBeNull();
  type("Код из письма", "012345"); click("Подтвердить почту");
  await waitFor(() => expect(api.verifyEmail).toHaveBeenCalledWith("012345", PASSWORD, "alice@example.com"));
});
it("preserves the entered code and reuses the pending registration after going back unchanged", async () => {
  playerReview(); consent(); await verifyScreen(); type("Код из письма", "123456");
  click("Назад"); await verifyScreen();
  expect(value("Код из письма")).toBe("123456"); expect(api.register).toHaveBeenCalledTimes(1);
});
it("allows email correction without losing the remaining draft and obtains a fresh code", async () => {
  await coachEvidence(); evidence(); await verifyScreen();
  click("Изменить адрес"); expect(value("Имя")).toBe("Алиса"); expect(value("Пароль")).toBe(PASSWORD);
  type("Email", "new@example.com"); forward(); forward();
  expect(screen.getByText("license.pdf")).toBeTruthy();
  api.register.mockResolvedValueOnce({ email: "new@example.com" });
  await verifyScreen();
  expect(api.register).toHaveBeenCalledTimes(2);
  expect(screen.getByText("new@example.com")).toBeTruthy();
});
it("routes server errors to the correct earlier step with the draft preserved", async () => {
  playerReview(); consent();
  api.register.mockRejectedValueOnce(new ApiError(409, "email_taken", "Этот адрес уже занят", "email"));
  click("Получить код подтверждения");
  await screen.findByText("Этот адрес уже занят");
  expect(screen.getByText("Шаг 2 из 4")).toBeTruthy();
  expect(value("Пароль")).toBe(PASSWORD);
  expect(screen.getByRole("link", { name: "восстановить пароль" })).toBeTruthy();
  click("Назад"); expect(value("Имя")).toBe("Алиса");
});
it("preserves the selected booking destination", async () => {
  start("player", "?next=%2F%3Fbook%3Dlisting-42"); name(); forward(); credentials(); forward(); consent(); await verifyScreen();
  expect(api.register).toHaveBeenCalledWith(expect.objectContaining({ next: "/?book=listing-42" }));
});
it("resets role-specific consents but preserves the account draft when changing roles", async () => {
  await coachEvidence(); evidence(); click("Назад"); click("Назад"); click("Изменить роль");
  fireEvent.click(screen.getByRole("radio", { name: /Я игрок/ }));
  expect(value("Имя")).toBe("Алиса"); forward(); expect(value("Пароль")).toBe(PASSWORD); forward();
  expect((screen.getAllByRole("checkbox") as HTMLInputElement[]).every(box => !box.checked)).toBe(true);
  expect(screen.getAllByRole("checkbox")).toHaveLength(2);
});
it("blocks repeated submits and navigation while a registration request is pending", async () => {
  let resolve!: (value: { email: string }) => void;
  api.register.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
  playerReview(); consent(); click("Получить код подтверждения");
  expect(screen.getByRole("button", { name: "Назад" }).hasAttribute("disabled")).toBe(true);
  fireEvent.submit(document.querySelector("form")!);
  expect(api.register).toHaveBeenCalledTimes(1);
  await act(async () => resolve({ email: "alice@example.com" }));
  expect(screen.getByText("Шаг 4 из 4")).toBeTruthy();
});
it("does not consume the same confirmation code twice on repeated submission", async () => {
  playerReview(); consent(); await verifyScreen();
  let finish!: (result: authApi.VerifyResult) => void;
  api.verifyEmail.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  type("Код из письма", "012345");
  const form = screen.getByLabelText("Код из письма").closest("form")!;
  fireEvent.submit(form); fireEvent.submit(form);
  expect(api.verifyEmail).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("button", { name: "Назад" }).hasAttribute("disabled")).toBe(true);
  await act(async () => finish({ email: "alice@example.com", session: null }));
});
