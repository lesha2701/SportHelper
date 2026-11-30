"""Application configuration loaded from environment / .env file.

Two instances (sandbox and main) run from the same codebase but with
different env files. Point ENV_FILE at the desired file before starting
the process (defaults to ".env" in the repository root):

    ENV_FILE=.env.sandbox python -m app.main
"""
from __future__ import annotations

import os
import re
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
DATABASE_DIR = PROJECT_ROOT / "database"

_env_file_name = os.environ.get("ENV_FILE", ".env")
_env_file_path = Path(_env_file_name)
if not _env_file_path.is_absolute():
    _env_file_path = PROJECT_ROOT / _env_file_path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_env_file_path),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_mode: str = Field(default="sandbox", alias="APP_MODE")

    # Master switch for the whole Telegram integration (notifications, /start, "Connect Telegram").
    # Off by default: the server cannot always reach api.telegram.org, and then nothing may depend on it.
    telegram_enabled: bool = Field(default=False, alias="TELEGRAM_ENABLED")
    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    telegram_bot_username: str = Field(default="", alias="TELEGRAM_BOT_USERNAME")
    # Outbound HTTP CONNECT or SOCKS5 proxy for Bot API calls from both processes.
    # Leave empty when the server can reach Telegram directly.
    telegram_proxy_url: str = Field(default="", alias="TELEGRAM_PROXY_URL")

    # VK community messages. Disabled until the community and Callback API are configured.
    vk_enabled: bool = Field(default=False, alias="VK_ENABLED")
    vk_group_id: int = Field(default=0, alias="VK_GROUP_ID")
    vk_group_url: str = Field(default="", alias="VK_GROUP_URL")
    vk_group_token: str = Field(default="", alias="VK_GROUP_TOKEN")
    vk_callback_secret: str = Field(default="", alias="VK_CALLBACK_SECRET")
    vk_confirmation_code: str = Field(default="", alias="VK_CONFIRMATION_CODE")

    database_url: str = Field(
        default="postgresql://teamflow:teamflow@localhost:5432/teamflow_sandbox",
        alias="DATABASE_URL",
    )
    database_pool_min_size: int = Field(default=1, alias="DATABASE_POOL_MIN_SIZE")
    database_pool_max_size: int = Field(default=10, alias="DATABASE_POOL_MAX_SIZE")

    # Server secret used to derive per-session CSRF tokens and the key that
    # encrypts stored TOTP secrets. Sessions themselves are random opaque ids
    # (see app/security/sessions.py), not JWTs.
    jwt_secret: str = Field(default="change-me-to-a-long-random-string", alias="JWT_SECRET")

    # Public address of the website, used to build links in emails and in the
    # Telegram bot. No trailing slash.
    # MINI_APP_URL (the old name of this setting) is still honoured.
    app_base_url: str = Field(
        default="http://localhost:5173",
        validation_alias=AliasChoices("APP_BASE_URL", "MINI_APP_URL"),
    )

    # --- Sessions & cookies ---------------------------------------------------
    session_lifetime_days: int = Field(default=30, alias="SESSION_LIFETIME_DAYS")
    # Hard cap regardless of activity, so a stolen cookie can't live forever.
    session_absolute_max_days: int = Field(default=90, alias="SESSION_ABSOLUTE_MAX_DAYS")
    # `Secure` + the `__Host-` cookie prefix. Left unset it follows APP_BASE_URL
    # (https:// -> secure), so a production .env that forgets it is still safe.
    cookie_secure: bool | None = Field(default=None, alias="COOKIE_SECURE")
    # lax: the site and /api share one origin behind the reverse proxy. Use
    # "none" (requires COOKIE_SECURE=true) only if the API lives on another site.
    cookie_samesite: str = Field(default="lax", alias="COOKIE_SAMESITE")
    # Leave empty for a host-only cookie (recommended).
    cookie_domain: str = Field(default="", alias="COOKIE_DOMAIN")
    # Trust the X-Forwarded-For header set by the reverse proxy (Caddy) when
    # working out the client IP for rate limits and session lists.
    trust_proxy_headers: bool = Field(default=False, alias="TRUST_PROXY_HEADERS")
    # X-Forwarded-For is only believed when the TCP peer itself is one of these
    # (the reverse proxy / docker network). Anyone else can't spoof their IP.
    trusted_proxy_cidrs: str = Field(
        default="127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7",
        alias="TRUSTED_PROXY_CIDRS",
    )
    # Session tokens may also be presented as `Authorization: Bearer` (scripts,
    # Swagger). Off by default: the browser site only needs the HttpOnly cookie.
    bearer_auth_enabled: bool = Field(default=False, alias="BEARER_AUTH_ENABLED")
    # Native mobile app: POST /api/auth/mobile/login returns the session token and Bearer is
    # accepted for it, independently of BEARER_AUTH_ENABLED. Off by default.
    mobile_auth_enabled: bool = Field(default=False, alias="MOBILE_AUTH_ENABLED")
    # --- Push notifications (docs/push.md). Each side is switched on by having its credentials; without them nothing is sent
    # and the bell inside the app still shows everything. ---
    # APNs (iPhone): the .p8 key of the Apple developer account (the PEM text; "\n" written as \n is accepted).
    apns_key_id: str = Field(default="", alias="APNS_KEY_ID")
    apns_team_id: str = Field(default="", alias="APNS_TEAM_ID")
    apns_bundle_id: str = Field(default="", alias="APNS_BUNDLE_ID")
    apns_private_key: str = Field(default="", alias="APNS_PRIVATE_KEY")
    # A build run from Xcode gets sandbox tokens; the App Store and TestFlight builds get production ones.
    apns_sandbox: bool = Field(default=False, alias="APNS_SANDBOX")
    # FCM (Android): the service-account JSON of the Firebase project, as the JSON text itself.
    fcm_service_account_json: str = Field(default="", alias="FCM_SERVICE_ACCOUNT_JSON")
    push_timeout_seconds: float = Field(default=10.0, gt=0, le=60, alias="PUSH_TIMEOUT_SECONDS")

    # Swagger/ReDoc/openapi.json. Default: on for sandbox, off when APP_MODE=main.
    api_docs_enabled: bool | None = Field(default=None, alias="API_DOCS_ENABLED")

    # --- Passwords ---------------------------------------------------------------
    password_min_length: int = Field(default=12, alias="PASSWORD_MIN_LENGTH")
    password_max_length: int = Field(default=512, alias="PASSWORD_MAX_LENGTH")
    # Argon2id cost (defaults are the RFC 9106 "low memory" profile).
    argon2_time_cost: int = Field(default=3, alias="ARGON2_TIME_COST")
    argon2_memory_kib: int = Field(default=65536, alias="ARGON2_MEMORY_KIB")
    argon2_parallelism: int = Field(default=4, alias="ARGON2_PARALLELISM")
    # Reject passwords found in known breaches via the Have I Been Pwned
    # range API. Only the first 5 characters of the password's SHA-1 leave the
    # server (k-anonymity); on a network error the check is skipped.
    password_breach_check: bool = Field(default=False, alias="PASSWORD_BREACH_CHECK")

    # --- One-time links ------------------------------------------------------------
    email_verify_ttl_hours: int = Field(default=24, alias="EMAIL_VERIFY_TTL_HOURS")
    password_reset_ttl_minutes: int = Field(default=30, alias="PASSWORD_RESET_TTL_MINUTES")
    email_change_ttl_hours: int = Field(default=24, alias="EMAIL_CHANGE_TTL_HOURS")
    telegram_token_ttl_minutes: int = Field(default=30, alias="TELEGRAM_TOKEN_TTL_MINUTES")

    # --- Brute-force protection ------------------------------------------------------
    # Per-IP / per-email request limits on the auth endpoints (login, register,
    # password reset, ...). Disable only in automated tests.
    auth_rate_limit_enabled: bool = Field(default=True, alias="AUTH_RATE_LIMIT_ENABLED")
    login_max_failures: int = Field(default=5, alias="LOGIN_MAX_FAILURES")
    login_lockout_minutes: int = Field(default=15, alias="LOGIN_LOCKOUT_MINUTES")

    # --- Legal & lifecycle -------------------------------------------------------------
    terms_version: str = Field(default="2026-10", alias="TERMS_VERSION")
    # An account scheduled for deletion is anonymised after this many days.
    account_deletion_grace_days: int = Field(default=14, alias="ACCOUNT_DELETION_GRACE_DAYS")

    # --- Email (SMTP) --------------------------------------------------------------------
    # Leave SMTP_HOST empty to disable sending. In non-production (APP_MODE
    # != main) the message is then printed to the log so links can be copied;
    # in production nothing sensitive is ever logged.
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    # "starttls" (port 587), "ssl" (port 465) or "none" (e.g. Mailpit on 1025).
    smtp_security: str = Field(default="starttls", alias="SMTP_SECURITY")
    smtp_from: str = Field(default="SportArenaGlobal <no-reply@localhost>", alias="SMTP_FROM")
    smtp_timeout_seconds: int = Field(default=15, alias="SMTP_TIMEOUT_SECONDS")

    # --- Admins ------------------------------------------------------------------------------
    # Verified accounts with these emails are administrators in the web API.
    # Admin rights can only be granted here (trusted configuration), never
    # through an API request. Financial operations additionally require MFA.
    admin_emails: str = Field(default="", alias="ADMIN_EMAILS")
    admin_mfa_session_hours: int = Field(default=12, alias="ADMIN_MFA_SESSION_HOURS")
    # Irreversible admin actions (deleting files from storage, deleting a listing) need the second
    # factor to have been entered this recently, not merely somewhere in the session window above.
    # How many changes (block, hide, resolve, delete...) one administrator may make per minute - a stolen session
    # cannot be used to rip through the data at machine speed.
    admin_write_limit_per_minute: int = Field(default=60, ge=1, le=1000, alias="ADMIN_WRITE_LIMIT_PER_MINUTE")
    admin_sensitive_mfa_minutes: int = Field(default=10, ge=1, le=240, alias="ADMIN_SENSITIVE_MFA_MINUTES")

    cors_origins: str = Field(default="http://localhost:5173", alias="CORS_ORIGINS")

    backend_host: str = Field(default="0.0.0.0", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")

    # --- Online payments (ЮKassa) and the finance contour. EVERY switch is off by default. ------------------------------
    yookassa_enabled: bool = Field(default=False, alias="YOOKASSA_ENABLED")
    yookassa_shop_id: str = Field(default="", alias="YOOKASSA_SHOP_ID")
    yookassa_secret_key: str = Field(default="", alias="YOOKASSA_SECRET_KEY")
    yookassa_api_url: str = Field(default="https://api.yookassa.ru/v3", alias="YOOKASSA_API_URL")
    # Where the customer comes back to after paying (empty: <APP_BASE_URL>/payments/return). ?booking=<id> is appended.
    yookassa_return_url: str = Field(default="", alias="YOOKASSA_RETURN_URL")
    # Fiscal receipt (54-FZ) data is sent only when the shop's cash register is connected to ЮKassa and this is switched on.
    yookassa_send_receipt: bool = Field(default=False, alias="YOOKASSA_SEND_RECEIPT")
    yookassa_vat_code: int = Field(default=1, ge=1, le=12, alias="YOOKASSA_VAT_CODE")
    # The owner's written confirmation that the shop's fiscalisation was checked (cash register connected in ЮKassa or a receipt is
    # not required for this business). With APP_MODE=main the backend refuses to start with YOOKASSA_ENABLED=true unless either
    # receipts are sent (YOOKASSA_SEND_RECEIPT) or this is true - nobody can switch real payments on without answering the question.
    yookassa_fiscalization_confirmed: bool = Field(default=False, alias="YOOKASSA_FISCALIZATION_CONFIRMED")
    # Accept notifications only from ЮKassa's published address ranges (one layer; the payment is ALWAYS re-read from the API too).
    yookassa_webhook_ip_check: bool = Field(default=True, alias="YOOKASSA_WEBHOOK_IP_CHECK")

    # The platform's commission, a percentage of the price. Read ONLY when a payment obligation is created and then frozen in it.
    platform_commission_percent: Decimal = Field(default=Decimal("10"), ge=0, le=50, alias="PLATFORM_COMMISSION_PERCENT")
    # «Подобрать тренера»: the platform's share of the FIRST session with a client the platform brought (frozen in the offer),
    # and how long the trainer / the athlete have to answer an offer.
    match_first_session_commission_percent: Decimal = Field(default=Decimal("50"), ge=0, le=100, alias="MATCH_FIRST_SESSION_COMMISSION_PERCENT")
    match_coach_reply_hours: int = Field(default=48, ge=1, le=720, alias="MATCH_COACH_REPLY_HOURS")
    match_athlete_reply_hours: int = Field(default=72, ge=1, le=720, alias="MATCH_ATHLETE_REPLY_HOURS")
    # How long after the athlete chose the trainer their bookings with this trainer follow the matching rules.
    match_attribution_days: int = Field(default=30, ge=1, le=365, alias="MATCH_ATTRIBUTION_DAYS")
    # An athlete who cancels a confirmed booking at least this many hours before the start gets the money back in full; later, nothing.
    cancel_free_hours: int = Field(default=24, ge=0, le=720, alias="CANCEL_FREE_HOURS")
    trainer_min_withdrawal_rub: int = Field(default=10000, ge=1, alias="TRAINER_MIN_WITHDRAWAL_RUB")
    trainer_balance_enabled: bool = Field(default=False, alias="TRAINER_BALANCE_ENABLED")
    trainer_withdrawals_enabled: bool = Field(default=False, alias="TRAINER_WITHDRAWALS_ENABLED")
    # Confirming a REAL payout in the admin panel stays blocked until this is switched on.
    trainer_payout_confirmation_enabled: bool = Field(default=False, alias="TRAINER_PAYOUT_CONFIRMATION_ENABLED")
    # Who may act on money in the admin panel (a subset of ADMIN_EMAILS is expected; empty = nobody).
    finance_admin_emails: str = Field(default="", alias="FINANCE_ADMIN_EMAILS")
    # When on, the administrator who approved a payout cannot be the one who confirms it was paid.
    finance_two_person_rule: bool = Field(default=False, alias="FINANCE_TWO_PERSON_RULE")
    # "admin": a finance administrator releases each earning after checking it. "auto_after_hold": released by itself
    # EARNING_HOLD_HOURS after the trainer marked the session conducted (only if nobody froze it).
    earning_release_mode: str = Field(default="admin", pattern="^(admin|auto_after_hold)$", alias="EARNING_RELEASE_MODE")
    earning_hold_hours: int = Field(default=72, ge=0, le=24 * 60, alias="EARNING_HOLD_HOURS")
    # On a refund the platform's commission is returned in proportion (a business rule to be confirmed).
    refund_returns_commission: bool = Field(default=True, alias="REFUND_RETURNS_COMMISSION")
    # Reconciliation with ЮKassa: only unfinished attempts, younger than this many hours, a bounded batch per tick.
    reconcile_max_age_hours: int = Field(default=72, ge=1, alias="PAYMENT_RECONCILE_MAX_AGE_HOURS")
    reconcile_batch_size: int = Field(default=20, ge=1, le=200, alias="PAYMENT_RECONCILE_BATCH")
    withdrawal_requests_per_hour: int = Field(default=5, ge=1, alias="WITHDRAWAL_REQUESTS_PER_HOUR")

    # --- Automatic payouts (docs/payouts-automation.md). OFF by default; a person still does everything while it is off. ---
    # "manual": nothing is sent by the system. "fake": a pretend bank for local development and tests (refused in production).
    # A real provider is added when the bank / ЮKassa confirm the terms.
    payout_provider: str = Field(default="manual", pattern="^(manual|fake)$", alias="PAYOUT_PROVIDER")
    payouts_auto_enabled: bool = Field(default=False, alias="PAYOUTS_AUTO_ENABLED")
    # The trainer can still cancel the request during this time; the system touches it only afterwards.
    payout_auto_delay_minutes: int = Field(default=10, ge=0, le=24 * 60, alias="PAYOUT_AUTO_DELAY_MINUTES")
    # Above these a request is left for a person (every number is in roubles).
    payout_auto_max_rub: int = Field(default=5000, ge=1, alias="PAYOUT_AUTO_MAX_RUB")
    payout_auto_daily_trainer_rub: int = Field(default=15000, ge=1, alias="PAYOUT_AUTO_DAILY_TRAINER_RUB")
    payout_auto_daily_total_rub: int = Field(default=300000, ge=1, alias="PAYOUT_AUTO_DAILY_TOTAL_RUB")
    # Requisites that this trainer has not been paid to before wait this long (a hijacked account cannot cash out at once);
    # the very first payout of every trainer is always made by a person.
    payout_new_details_cooldown_hours: int = Field(default=72, ge=0, le=24 * 30, alias="PAYOUT_NEW_DETAILS_COOLDOWN_HOURS")
    # How long a payout may stay without an answer from the provider before it is escalated.
    payout_unknown_escalate_minutes: int = Field(default=30, ge=1, alias="PAYOUT_UNKNOWN_ESCALATE_MINUTES")
    payout_batch_size: int = Field(default=10, ge=1, le=100, alias="PAYOUT_BATCH")

    invite_expiration_hours: int = Field(default=24, alias="INVITE_EXPIRATION_HOURS")

    yandex_disk_oauth_token: str = Field(default="", alias="YANDEX_DISK_OAUTH_TOKEN")
    yandex_disk_root_folder: str = Field(default="/TeamFlow", alias="YANDEX_DISK_ROOT_FOLDER")

    yandex_ai_api_key: str = Field(default="", alias="YANDEX_API_KEY")
    yandex_ai_folder_id: str = Field(default="", alias="YANDEX_FOLDER_ID")
    yandex_ai_model: str = Field(default="yandexgpt", alias="YANDEX_MODEL")
    yandex_ai_base_url: str = Field(default="https://ai.api.cloud.yandex.net/v1", alias="YANDEX_BASE_URL")

    max_image_size_mb: int = Field(default=10, alias="MAX_IMAGE_SIZE_MB")
    max_video_size_mb: int = Field(default=100, alias="MAX_VIDEO_SIZE_MB")
    max_video_duration_seconds: int = Field(default=60, alias="MAX_VIDEO_DURATION_SECONDS")
    upload_chunk_size_kb: int = Field(default=512, alias="UPLOAD_CHUNK_SIZE_KB")
    # Photos are verified and re-encoded before they reach Yandex.Disk (see app/services/images.py).
    image_max_pixels: int = Field(default=64_000_000, alias="IMAGE_MAX_PIXELS")
    image_optimize_concurrency: int = Field(default=2, ge=1, le=8, alias="IMAGE_OPTIMIZE_CONCURRENCY")
    http_client_timeout_seconds: int = Field(default=15, alias="HTTP_CLIENT_TIMEOUT_SECONDS")
    rate_limit_per_minute: int = Field(default=300, alias="RATE_LIMIT_PER_MINUTE")

    background_task_interval_seconds: int = Field(default=30, alias="BACKGROUND_TASK_INTERVAL_SECONDS")
    soft_delete_retention_days: int = Field(default=30, alias="SOFT_DELETE_RETENTION_DAYS")
    notification_max_attempts: int = Field(default=5, alias="NOTIFICATION_MAX_ATTEMPTS")
    notification_retry_delay_seconds: int = Field(default=60, alias="NOTIFICATION_RETRY_DELAY_SECONDS")
    task_deadline_reminder_hours_before: int = Field(default=24, alias="TASK_DEADLINE_REMINDER_HOURS_BEFORE")

    # "Time to train" re-engagement nudges (app/services/nudges.py).
    nudge_enabled: bool = Field(default=True, alias="NUDGE_ENABLED")
    # Users have no stored timezone, so the send window is in one project-wide zone.
    nudge_timezone: str = Field(default="Europe/Moscow", alias="NUDGE_TIMEZONE")
    nudge_window_start_hour: int = Field(default=17, alias="NUDGE_WINDOW_START_HOUR")
    nudge_window_end_hour: int = Field(default=20, alias="NUDGE_WINDOW_END_HOUR")
    # At most one nudge per this many hours per user (40h ~ "every other day" with a daily window).
    nudge_min_interval_hours: int = Field(default=40, alias="NUDGE_MIN_INTERVAL_HOURS")
    # Don't nudge someone who opened the app within this many hours.
    nudge_inactive_after_hours: int = Field(default=24, alias="NUDGE_INACTIVE_AFTER_HOURS")
    # After this many nudges in a row without the user coming back, stop until they do.
    nudge_max_unanswered: int = Field(default=3, alias="NUDGE_MAX_UNANSWERED")
    nudge_batch_size: int = Field(default=200, alias="NUDGE_BATCH_SIZE")

    # The platform's clock for session times (app/core/session_time.py). Coach hours, bookings, trainings and matches are kept as
    # wall-clock times of this zone ("в 10:00"); bookings.starts_at writes them with a UTC label (10:00Z = 10:00 here), and every
    # client shows them as they are. Comparing them with the real current moment goes through this zone. Users have no zone of
    # their own; changing this setting re-reads every stored session time in the new zone.
    session_timezone: str = Field(default="Europe/Moscow", alias="SESSION_TIMEZONE")

    # Telling an out-of-date mobile app to update (app/core/client_version.py). A minimum left empty means every version is accepted. The
    # apps send X-Client-Platform and X-Client-Version; a request of an app older than the minimum is answered with 426. «Latest» only
    # makes the app offer an update without forcing it. The store links are shown on the update screen.
    min_client_version_ios: str = Field(default="", alias="MIN_CLIENT_VERSION_IOS")
    min_client_version_android: str = Field(default="", alias="MIN_CLIENT_VERSION_ANDROID")
    latest_client_version_ios: str = Field(default="", alias="LATEST_CLIENT_VERSION_IOS")
    latest_client_version_android: str = Field(default="", alias="LATEST_CLIENT_VERSION_ANDROID")
    app_store_url: str = Field(default="", alias="APP_STORE_URL")
    play_store_url: str = Field(default="", alias="PLAY_STORE_URL")

    @field_validator("min_client_version_ios", "min_client_version_android", "latest_client_version_ios", "latest_client_version_android")
    @classmethod
    def _a_dotted_version_or_nothing(cls, value: str) -> str:
        # A typo («1.4.x») must stop the server at start, not silently let every old app through or lock every app out.
        from app.core.client_version import parse_version

        value = value.strip()
        if value and parse_version(value) is None:
            raise ValueError("a client version must be dotted numbers like 1.4.0")
        return value

    @field_validator("app_store_url", "play_store_url")
    @classmethod
    def _a_web_link_or_nothing(cls, value: str) -> str:
        value = value.strip()
        if value and not value.startswith("https://"):
            raise ValueError("a store link must start with https://")
        return value

    def client_policy(self, platform: str) -> tuple[str, str, str]:
        """(minimum version, latest version, update link) of the platform's app; empty strings where nothing is set."""
        if platform == "ios":
            return self.min_client_version_ios, self.latest_client_version_ios, self.app_store_url
        return self.min_client_version_android, self.latest_client_version_android, self.play_store_url

    @field_validator("session_timezone")
    @classmethod
    def _known_session_timezone(cls, value: str) -> str:
        # The name also goes into SQL text (AT TIME ZONE '...'), so only a real IANA zone name is accepted.
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_+\-/]*", value):
            raise ValueError("SESSION_TIMEZONE must be an IANA time zone name, e.g. Europe/Moscow")
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown SESSION_TIMEZONE: {value}") from exc
        return value

    @field_validator("cookie_secure", "api_docs_enabled", mode="before")
    @classmethod
    def _blank_means_unset(cls, value):
        # `COOKIE_SECURE=` / `API_DOCS_ENABLED=` left empty in a .env file means "decide automatically".
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def admin_emails_list(self) -> list[str]:
        """The exact, lower-cased addresses allowed to be administrators. Whitespace is trimmed and empty
        entries are ignored; an entry that is not an address (no single "@" with text on both sides, or
        containing whitespace) is dropped rather than guessed at - it can never match a real account, and
        nothing here ever matches by domain or by part of an address."""
        return [email for email in self._raw_admin_entries if _looks_like_email(email)]

    @property
    def admin_emails_ignored(self) -> int:
        """How many configured entries were dropped as malformed (for a startup warning; never the values)."""
        return sum(1 for email in self._raw_admin_entries if not _looks_like_email(email))

    @property
    def _raw_admin_entries(self) -> list[str]:
        return [part.strip().lower() for part in self.admin_emails.split(",") if part.strip()]

    @property
    def allowed_origins(self) -> set[str]:
        origins = set(self.cors_origins_list)
        if self.app_base_url:
            origins.add(self.app_base_url.rstrip("/"))
        return origins

    @property
    def docs_enabled(self) -> bool:
        return self.api_docs_enabled if self.api_docs_enabled is not None else self.app_mode != "main"

    @property
    def trusted_proxy_networks(self) -> tuple:
        return _parse_networks(self.trusted_proxy_cidrs)

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_base_url.lower().startswith("https://")

    @property
    def session_cookie_name(self) -> str:
        # The __Host- prefix makes browsers refuse a cookie that wasn't set
        # over HTTPS from this exact host (no Domain, Path=/), which blocks
        # cookie-injection from sibling subdomains. It needs Secure, so it is
        # only used when cookies are Secure.
        return "__Host-sag_session" if self.secure_cookies else "sag_session"

    @property
    def payments_configured(self) -> bool:
        """The shop keys are present. Enough to FOLLOW payments that already exist (confirm, reconcile, refund) - never to start one."""
        return bool(self.yookassa_shop_id and self.yookassa_secret_key)

    @property
    def payments_enabled(self) -> bool:
        """New online payments are offered only when it is switched on AND the shop keys are present. Switching it off during an
        incident stops NEW payments only: money that is already on its way is still confirmed and booked (payments_configured)."""
        return self.yookassa_enabled and self.payments_configured

    @property
    def payment_return_url(self) -> str:
        return (self.yookassa_return_url or f"{(self.app_base_url or '').rstrip('/')}/payments/return").rstrip("/")

    @property
    def finance_admin_emails_list(self) -> list[str]:
        """Exact, lower-cased addresses of the administrators allowed to act on money (same parsing rules as ADMIN_EMAILS)."""
        entries = [part.strip().lower() for part in self.finance_admin_emails.split(",")]
        return [email for email in entries if email and _looks_like_email(email)]

    @property
    def telegram_active(self) -> bool:
        """The integration is on AND configured; otherwise notifications live in the app's bell only."""
        return self.telegram_enabled and bool(self.telegram_bot_token)

    @property
    def vk_active(self) -> bool:
        return all((self.vk_enabled, self.vk_group_id > 0, self.vk_group_url,
                    self.vk_group_token, self.vk_callback_secret, self.vk_confirmation_code))


_EMAIL_SHAPE = re.compile(r"^[^@\s*?%,;]+@[^@\s*?%,;]+\.[^@\s*?%,;]+$")


def _looks_like_email(value: str) -> bool:
    """One "@", text on both sides, a dot in the domain, no whitespace and no wildcard characters:
    the allowlist is compared for exact equality, so anything that is not a plain address is noise."""
    return bool(_EMAIL_SHAPE.match(value))


def production_problems(settings: "Settings") -> tuple[list[str], list[str]]:
    """(fatal, warnings) for APP_MODE=main. Fatal ones mean the site would run with
    credentials/cookies that are not safe, so the backend refuses to start rather than
    quietly serving logins over a weak setup."""
    if settings.app_mode != "main":
        return [], []
    fatal: list[str] = []
    warnings: list[str] = []
    secret = settings.jwt_secret
    if secret == "change-me-to-a-long-random-string" or len(secret) < 32:
        fatal.append("JWT_SECRET must be a random string of at least 32 characters (openssl rand -hex 32)")
    if not settings.app_base_url.lower().startswith("https://"):
        fatal.append("APP_BASE_URL must be the public https:// address of the site")
    if settings.cookie_secure is False:
        fatal.append("COOKIE_SECURE=false is not allowed in production: session cookies must be Secure")
    if settings.cookie_samesite.lower() == "none" and not settings.secure_cookies:
        fatal.append("COOKIE_SAMESITE=none requires Secure cookies")
    origins = settings.cors_origins_list
    if "*" in origins:
        fatal.append("CORS_ORIGINS must list the exact site origin, not *")
    if settings.admin_emails_ignored:
        warnings.append(f"ADMIN_EMAILS: {settings.admin_emails_ignored} entr(y/ies) are not valid email addresses and were ignored")
    if not settings.smtp_host:
        warnings.append("SMTP_HOST is empty: nobody can confirm an email or reset a password")
    if any(not o.lower().startswith("https://") for o in origins):
        warnings.append("CORS_ORIGINS contains a non-https origin")
    if not settings.trust_proxy_headers:
        warnings.append("TRUST_PROXY_HEADERS is off: behind a reverse proxy every visitor shares the proxy's address in rate limits")
    if settings.yookassa_enabled:
        if not settings.payments_configured:
            fatal.append("YOOKASSA_ENABLED=true needs YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY")
        return_url = settings.payment_return_url.lower()
        if not return_url.startswith("https://"):
            fatal.append("YOOKASSA_RETURN_URL must be an https:// address of the site (empty = APP_BASE_URL/payments/return)")
        elif not return_url.startswith(settings.app_base_url.rstrip("/").lower() + "/"):
            fatal.append("YOOKASSA_RETURN_URL must be on the same site as APP_BASE_URL")
        if not settings.yookassa_api_url.lower().startswith("https://"):
            fatal.append("YOOKASSA_API_URL must be https://")
        if not (settings.yookassa_send_receipt or settings.yookassa_fiscalization_confirmed):
            fatal.append(
                "YOOKASSA_ENABLED=true needs a decision on fiscal receipts: set YOOKASSA_SEND_RECEIPT=true (cash register connected in ЮKassa) "
                "or, if the accountant confirmed no receipt is needed, YOOKASSA_FISCALIZATION_CONFIRMED=true"
            )
        if settings.yookassa_webhook_ip_check and not settings.trust_proxy_headers:
            fatal.append(
                "YOOKASSA_WEBHOOK_IP_CHECK=true needs TRUST_PROXY_HEADERS=true behind the reverse proxy (otherwise every notification looks "
                "like it comes from the proxy and is refused); or set YOOKASSA_WEBHOOK_IP_CHECK=false"
            )
    if settings.payout_provider == "fake":
        fatal.append("PAYOUT_PROVIDER=fake is a pretend bank and is not allowed in production")
    if settings.payouts_auto_enabled and settings.payout_provider == "manual":
        fatal.append("PAYOUTS_AUTO_ENABLED=true needs a payout provider (PAYOUT_PROVIDER)")
    if settings.payouts_auto_enabled and not settings.finance_admin_emails_list:
        fatal.append("PAYOUTS_AUTO_ENABLED=true needs FINANCE_ADMIN_EMAILS: someone must be told when automation stops")
    if settings.bearer_auth_enabled:
        warnings.append("BEARER_AUTH_ENABLED is on: session tokens are accepted outside the HttpOnly cookie")
    if settings.mobile_auth_enabled:
        warnings.append("MOBILE_AUTH_ENABLED is on: the mobile app signs in with a Bearer session token")
    if settings.docs_enabled:
        warnings.append("API docs (Swagger) are enabled")
    return fatal, warnings


@lru_cache
def _parse_networks(raw: str) -> tuple:
    import ipaddress

    return tuple(ipaddress.ip_network(part.strip(), strict=False) for part in raw.split(",") if part.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
