import { CoachApplicationGate } from "./components/auth/CoachApplicationGate";
import { lazy, Suspense, useEffect, type ReactNode } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { loginUrl, navigate, safeNext, useLocation } from "./router";
import { ClaimAccountPage } from "./components/auth/ClaimAccountPage";
import { LoginPage } from "./components/auth/LoginPage";
import { RegisterPage } from "./components/auth/RegisterPage";
import {
  ConfirmEmailChangePage,
  ForgotPasswordPage,
  PasswordChangedPage,
  ResetPasswordPage,
  VerifyEmailPage,
} from "./components/auth/TokenPages";
import { BlogApp } from "./components/blog/BlogApp";
import { LegalDocumentPage } from "./components/legal/LegalDocumentPage";
import { documentByPath } from "./legal/documents";
import { NotFoundPage } from "./components/public/NotFoundPage";
import { HomePage } from "./components/public/HomePage";
import { PublicCoachesPage } from "./components/public/PublicCoachesPage";
import { CookieBanner } from "./components/shared/CookieBanner";
import { StateScreen } from "./components/StateScreen";
import { PaymentReturnPage } from "./components/payments/PaymentReturnPage";
import { Workspace } from "./Workspace";

// The administration code is only downloaded by a signed-in administrator who opens /admin. That is a
// convenience, not protection: every admin request is checked again on the server.
const ContestPage = lazy(() => import("./components/contests/ContestPage").then(m => ({ default: m.ContestPage })));
const AdminApp = lazy(() => import("./components/admin/AdminApp"));
const ForCoachesPage = lazy(() => import("./components/public/ForCoachesPage").then(m => ({ default: m.ForCoachesPage })));

function Redirect({ to }: { to: string }) {
  useEffect(() => {
    navigate(to, { replace: true });
  }, [to]);
  return <StateScreen kind="loading" title="Переходим…" />;
}

/** Links that only make sense inside the signed-in app (a team invite, a
 * notification's deep link, a booking started as a guest). */
const APP_INTENT_PARAMS = ["invite", "open", "book", "coach", "listing", "match"];

/** Pages that work the same for guests and signed-in users (they are opened
 * from an email link, or are plain documents). */
function openPage(path: string): ReactNode | null {
  const legal = documentByPath(path);
  if (legal) return <LegalDocumentPage meta={legal} />;
  switch (path) {
    case "/verify-email":
      return <VerifyEmailPage />;
    case "/confirm-email-change":
      return <ConfirmEmailChangePage />;
    case "/reset-password":
      return <ResetPasswordPage />;
    case "/password-changed":
      return <PasswordChangedPage />;
    case "/claim":
      return <ClaimAccountPage />;
    default:
      return null;
  }
}

function Routes() {
  const { path, search } = useLocation();
  const { state, retry } = useAuth();

  // An advertising destination must remain readable without a session or API access.
  if (path === "/for-coaches") return <Suspense fallback={<StateScreen kind="loading" title="Загрузка…" />}><ForCoachesPage /></Suspense>;

  if (state.status === "loading") {
    return <StateScreen kind="loading" title="Загрузка…" />;
  }
  if (state.status === "error") {
    return <StateScreen kind="error" title="Нет связи с сервером" description={state.message} onRetry={retry} />;
  }

  const contestPath = path === "/contests" || /^\/contests\/[0-9a-f-]{36}$/i.test(path) ? path : null;

  const open = openPage(path);
  if (open) return <>{open}</>;
  // The blog is read by guests and signed-in people alike, on addresses that can be shared.
  const blogPath = path === "/blog" || path.startsWith("/blog/") ? path : null;

  const params = new URLSearchParams(search);

  if (state.status === "ready") {
    if (state.user.coachApplicationStatus && state.user.coachApplicationStatus !== "approved" && !state.user.isAdmin) return <CoachApplicationGate />;
    // Signed in: the auth pages have nothing to offer — continue where the person was headed.
    if (path === "/login" || path === "/register" || path === "/forgot-password") {
      return <Redirect to={safeNext(params.get("next")) ?? "/"} />;
    }
    // The public catalogue is the same screen inside the app, so booking, "my bookings" etc. all work.
    if (path === "/coaches") {
      const keep = new URLSearchParams();
      for (const key of ["coach", "listing", "match"]) if (params.get(key)) keep.set(key, params.get(key)!);
      return <Redirect to={`/${keep.size ? `?${keep}` : ""}`} />;
    }
    if (path === "/payments/return") return <PaymentReturnPage token={state.token} />;
    if (path === "/admin" || path.startsWith("/admin/")) {
      // Anyone who is not flagged as an administrator by the server is quietly sent to the home page.
      if (!state.user.isAdmin) return <Redirect to="/" />;
      return (
        <Suspense fallback={<StateScreen kind="loading" title="Загрузка…" />}>
          <AdminApp />
        </Suspense>
      );
    }
    if (path !== "/" && !blogPath && !contestPath) return <NotFoundPage />;
    return <Workspace key={path === "/" && APP_INTENT_PARAMS.some((key) => params.has(key)) ? search : "workspace"} token={state.token} blogPath={blogPath} contestPath={contestPath} />;
  }

  // Guest. Administration remains a quiet return to the public home.
  if (path === "/admin" || path.startsWith("/admin/")) return <Redirect to="/" />;
  if (contestPath) return <Suspense fallback={<StateScreen kind="loading" title="Загружаем конкурс…" />}><ContestPage id={contestPath.split("/")[2]} /></Suspense>;
  if (blogPath) return <BlogApp path={blogPath} />;
  if (path === "/payments/return") return <Redirect to={loginUrl(`${path}${search}`)} />; // sign in, then come straight back to the result
  switch (path) {
    case "/login":
      return <LoginPage />;
    case "/register":
      return <RegisterPage />;
    case "/forgot-password":
      return <ForgotPasswordPage />;
    case "/coaches":
      return <PublicCoachesPage />;
    case "/":
      if (APP_INTENT_PARAMS.some((key) => params.has(key))) {
        // Opened a link meant for the app: sign in first, then come straight back to it.
        return <Redirect to={loginUrl(`/${search}`)} />;
      }
      return <HomePage />;
    default:
      return <NotFoundPage />;
  }
}

/** The cookie question is for visitors who have no account yet. */
function GuestCookieBanner() {
  const { state } = useAuth();
  return state.status === "guest" ? <CookieBanner /> : null;
}

function App() {
  return (
    <AuthProvider>
      <Routes />
      <GuestCookieBanner />
    </AuthProvider>
  );
}

export default App;
