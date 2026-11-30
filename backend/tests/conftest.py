from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import asyncpg
import pytest
from fastapi.testclient import TestClient

from app.core import session_time
from app.services import email as email_service
from app.services.email import OutgoingEmail
from tests import real_db
from tests.fake_auth import FakeAuthStore
from tests.fake_auth import install as install_fake_auth

_shared_disk_storage: dict[str, bytes] = {}


class _FakeYandexDiskClient:
    """In-memory stand-in for YandexDiskClient so tests never hit the real
    Yandex.Disk API or require a configured OAuth token."""

    def __init__(self, settings):
        self.storage: dict[str, bytes] = _shared_disk_storage

    async def ensure_folder(self, path: str) -> None:
        return None

    async def upload(self, path: str, content) -> None:
        chunks = []
        async for chunk in content:
            chunks.append(chunk)
        self.storage[path] = b"".join(chunks)

    async def stream_download(self, path: str):
        yield self.storage.get(path, b"")

    async def delete(self, path: str) -> None:
        self.storage.pop(path, None)


@pytest.fixture(autouse=True)
def _fake_disk(monkeypatch: pytest.MonkeyPatch):
    """Replaces YandexDiskClient everywhere it's imported (the download path
    in api.routes.files, and the upload path in services.uploads) so tests
    never hit the real Yandex.Disk API even if a real token is configured
    in the developer's .env."""
    _shared_disk_storage.clear()
    import app.api.routes.admin_media as admin_media_module
    import app.api.routes.files as files_module
    import app.services.uploads as uploads_module

    monkeypatch.setattr(files_module, "YandexDiskClient", _FakeYandexDiskClient)
    monkeypatch.setattr(uploads_module, "YandexDiskClient", _FakeYandexDiskClient)
    monkeypatch.setattr(admin_media_module, "YandexDiskClient", _FakeYandexDiskClient)


_video_duration_queue: list[float] = []


@pytest.fixture(autouse=True)
def _fake_video_probe(monkeypatch: pytest.MonkeyPatch):
    """Replaces the ffprobe-shelling duration check with an in-memory stand-in
    — tests upload fake (non-playable) video bytes, so real ffprobe would
    reject every one of them. Defaults to a short, always-under-the-limit
    duration; queue_video_duration lets a test control it explicitly (e.g.
    to exercise the "video too long" rejection)."""
    _video_duration_queue.clear()
    import app.services.uploads as uploads_module

    async def fake_get_video_duration_seconds(path: str) -> float:
        if _video_duration_queue:
            return _video_duration_queue.pop(0)
        return 5.0

    monkeypatch.setattr(uploads_module, "get_video_duration_seconds", fake_get_video_duration_seconds)


@pytest.fixture
def queue_video_duration():
    def _queue(seconds: float) -> None:
        _video_duration_queue.append(seconds)

    return _queue


_ai_response_queue: list[str] = []


class _FakeYandexAIClient:
    """In-memory stand-in for YandexAIClient so tests never hit the real
    Yandex AI Studio API or require a configured API key. Tests queue up
    canned responses (JSON text for the draft features, plain text for the
    analysis features) via the queue_ai_response fixture."""

    def __init__(self, settings):
        pass

    async def complete(self, *, system_prompt: str, user_prompt: str) -> str:
        ai_prompts_sent.append((system_prompt, user_prompt))
        if _ai_response_queue:
            return _ai_response_queue.pop(0)
        return "Заглушка ответа ИИ."


ai_prompts_sent: list[tuple[str, str]] = []  # (system, user) of every fake AI call


@pytest.fixture(autouse=True)
def _fake_ai(monkeypatch: pytest.MonkeyPatch):
    _ai_response_queue.clear()
    ai_prompts_sent.clear()
    import app.services.ai as ai_service_module

    monkeypatch.setattr(ai_service_module, "YandexAIClient", _FakeYandexAIClient)


@pytest.fixture
def queue_ai_response():
    def _queue(text: str) -> None:
        _ai_response_queue.append(text)

    return _queue


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    """A TestClient wired to in-memory fake repositories instead of a real
    database, with TELEGRAM_BOT_TOKEN/JWT_SECRET set to known test values."""
    import app.api.deps as deps
    import app.main as main_module
    import app.repositories.exercises as exercises_module
    import app.repositories.files as files_module
    import app.repositories.plans as plans_module
    import app.repositories.profile_media as profile_media_module
    import app.repositories.bookings as bookings_module
    import app.repositories.profiles as profiles_module
    import app.repositories.teams as teams_module
    import app.repositories.matches as matches_module
    import app.repositories.metrics as metrics_module
    import app.repositories.notifications as notifications_module
    import app.repositories.personal_stats as personal_stats_module
    import app.repositories.reports as reports_module
    import app.repositories.task_templates as task_templates_module
    import app.repositories.tasks as tasks_module
    import app.repositories.trainings as trainings_module
    import app.repositories.training_feedback as training_feedback_module
    import app.repositories.training_workouts as training_workouts_module
    import app.repositories.users as users_module
    from app.config import get_settings

    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:test-bot-token")
    monkeypatch.setenv("TELEGRAM_BOT_USERNAME", "TestFlowBot")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("APP_BASE_URL", "http://localhost:5173")
    # Hermetic: nothing in a developer's real .env may leak into the tests.
    for hermetic in ("CORS_ORIGINS", "COOKIE_SECURE", "COOKIE_SAMESITE", "COOKIE_DOMAIN", "TRUST_PROXY_HEADERS",
                     "ADMIN_EMAILS", "ADMIN_TELEGRAM_IDS", "SESSION_LIFETIME_DAYS", "PASSWORD_BREACH_CHECK",
                     "TRUSTED_PROXY_CIDRS", "API_DOCS_ENABLED", "BEARER_AUTH_ENABLED", "MOBILE_AUTH_ENABLED"):
        monkeypatch.delenv(hermetic, raising=False)
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    # The test suite authenticates with `Authorization: Bearer <session>`; the
    # production default is cookie-only (see tests/test_auth_hardening.py).
    monkeypatch.setenv("BEARER_AUTH_ENABLED", "true")
    # Off unless a test turns it on (a developer's .env may enable it for the mobile app).
    monkeypatch.setenv("MOBILE_AUTH_ENABLED", "false")
    # Cheap Argon2 parameters keep hashing fast in tests (the hash is still
    # real Argon2id). Auth rate limits are switched back on by the tests that
    # exercise them; everything else registers many users from one "IP".
    monkeypatch.setenv("ARGON2_TIME_COST", "1")
    monkeypatch.setenv("ARGON2_MEMORY_KIB", "64")
    monkeypatch.setenv("ARGON2_PARALLELISM", "1")
    monkeypatch.setenv("AUTH_RATE_LIMIT_ENABLED", "false")
    monkeypatch.setenv("SMTP_HOST", "")
    # The rate limiter is real (not mocked) in tests — a single test can
    # legitimately fire more requests than a human would in a minute, so
    # keep it out of the way here rather than tripping on busy tests.
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "100000")
    # Never let tests fall through to a real YANDEX_DISK_OAUTH_TOKEN that
    # might be sitting in the developer's real .env — routes that forget to
    # mock YandexDiskClient must fail loudly (RuntimeError), not silently
    # hit the real Yandex.Disk API.
    monkeypatch.setenv("YANDEX_DISK_OAUTH_TOKEN", "")
    get_settings.cache_clear()

    if real_db.ENABLED:
        # Same tests, real PostgreSQL (see tests/real_db.py).
        real_client, cleanup = real_db.start(monkeypatch)
        try:
            yield real_client
        finally:
            cleanup()
            get_settings.cache_clear()
        return

    class FakePool:
        async def close(self) -> None:
            return None

    async def fake_create_pool(settings):
        return FakePool()

    async def fake_run_migrations(pool):
        return None

    async def fake_start_background_task(pool, settings):
        # The real background loop makes live Telegram API calls — never
        # start it against the fake pool used by the test client.
        return None

    def fake_attach_error_log_handler(pool):
        # Avoid piling up logging.Handler instances on the shared root
        # logger across the whole test session.
        return None

    monkeypatch.setattr(main_module, "create_pool", fake_create_pool)
    monkeypatch.setattr(main_module, "run_migrations", fake_run_migrations)
    monkeypatch.setattr(main_module, "_start_background_task", fake_start_background_task)
    monkeypatch.setattr(main_module, "_attach_error_log_handler", fake_attach_error_log_handler)

    auth_store = FakeAuthStore()
    install_fake_auth(monkeypatch, auth_store)
    users_store = auth_store.users  # UUID -> user row; other fakes iterate .values()
    player_store: dict = {}
    coach_store: dict = {}

    outbox: list[OutgoingEmail] = []

    async def fake_send_email(mail, settings):
        outbox.append(mail)
        return True

    monkeypatch.setattr(email_service, "send_email", fake_send_email)

    async def fake_get_player_profile(conn, user_id):
        return player_store.get(user_id)

    async def fake_get_coach_profile(conn, user_id):
        return coach_store.get(user_id)

    async def fake_get_public_player_profile(conn, user_id):
        profile = player_store.get(user_id)
        if profile is None:
            return None
        user_row = _find_user_by_id(user_id)
        return {
            "user_id": user_id,
            "full_name": profile["full_name"],
            "age": profile.get("age"),
            "height_cm": profile.get("height_cm"),
            "weight_kg": profile.get("weight_kg"),
            "sport": profile["sport"],
            "position": profile.get("position"),
            "level": profile.get("level"),
            "goals": profile.get("goals"),
            "load_restrictions": profile.get("load_restrictions"),
            "avatar_file_id": user_row.get("avatar_file_id") if user_row else None,
            "photo_url": user_row.get("photo_url") if user_row else None,
        }

    async def fake_get_public_coach_profile(conn, user_id):
        profile = coach_store.get(user_id)
        if profile is None:
            return None
        user_row = _find_user_by_id(user_id)
        return {
            "user_id": user_id,
            "full_name": profile["full_name"],
            "sport": profile["sport"],
            "experience_years": profile.get("experience_years"),
            "specialization": profile.get("specialization"),
            "description": profile.get("description"),
            "avatar_file_id": user_row.get("avatar_file_id") if user_row else None,
            "photo_url": user_row.get("photo_url") if user_row else None,
        }

    async def fake_upsert_player_profile(conn, user_id, **fields):
        now = datetime.now(timezone.utc)
        profile = player_store.get(user_id) or {"user_id": user_id, "created_at": now}
        profile.update(fields)
        profile["updated_at"] = now
        player_store[user_id] = profile
        return profile

    async def fake_upsert_coach_profile(conn, user_id, **fields):
        now = datetime.now(timezone.utc)
        profile = coach_store.get(user_id) or {"user_id": user_id, "created_at": now}
        profile.update(fields)
        profile["updated_at"] = now
        coach_store[user_id] = profile
        return profile

    import app.repositories.search as search_module

    async def fake_search_all(conn, user_id, query, admin_emails=()):
        # Only teams are backed by an in-memory store here; the real SQL is
        # exercised against the dev database (see the search route).
        needle = query.lower()
        my_team_ids = {tid for (tid, uid) in members_store if uid == user_id}
        return [
            {"type": "team", "id": t["id"], "title": t["name"], "subtitle": t.get("sport"), "team_id": t["id"], "on_date": None}
            for t in teams_store.values()
            if t["id"] in my_team_ids and needle in t["name"].lower()
        ]

    monkeypatch.setattr(search_module, "search_all", fake_search_all)
    monkeypatch.setattr(profiles_module, "get_player_profile", fake_get_player_profile)
    monkeypatch.setattr(profiles_module, "get_coach_profile", fake_get_coach_profile)
    monkeypatch.setattr(profiles_module, "get_public_coach_profile", fake_get_public_coach_profile)
    monkeypatch.setattr(profiles_module, "get_public_player_profile", fake_get_public_player_profile)
    monkeypatch.setattr(profiles_module, "upsert_player_profile", fake_upsert_player_profile)
    monkeypatch.setattr(profiles_module, "upsert_coach_profile", fake_upsert_coach_profile)

    def _find_user_by_id(user_id):
        for user in users_store.values():
            if user["id"] == user_id:
                return user
        return None

    import app.repositories.coach_reviews as coach_reviews_module

    reviews_store: dict = {}

    async def fake_get_rating_summary(conn, coach_user_id):
        ratings = [r["rating"] for r in reviews_store.values() if r["coach_user_id"] == coach_user_id]
        return {"average": (sum(ratings) / len(ratings)) if ratings else None, "count": len(ratings)}

    async def fake_list_recent_for_coach(conn, coach_user_id, limit=10):
        items = [r for r in reviews_store.values() if r["coach_user_id"] == coach_user_id]
        items.sort(key=lambda r: r["created_at"], reverse=True)
        result = []
        for r in items[:limit]:
            author = _find_user_by_id(r["athlete_user_id"])
            result.append(
                {
                    "id": r["id"],
                    "athlete_first_name": author["first_name"] if author else "",
                    "rating": r["rating"],
                    "text": r["text"],
                    "created_at": r["created_at"],
                }
            )
        return result

    monkeypatch.setattr(coach_reviews_module, "get_rating_summary", fake_get_rating_summary)
    monkeypatch.setattr(coach_reviews_module, "list_recent_for_coach", fake_list_recent_for_coach)

    bookings_store: dict = {}

    def _booking_view(record):
        # Mirrors the real repo's LEFT JOIN trainings/training_plans: the
        # plan is looked up fresh from the linked training every read, not
        # cached on the booking record, so a plan change is visible
        # immediately without re-touching bookings_store.
        view = dict(record)
        training = trainings_store.get(record["training_id"]) if record.get("training_id") else None
        plan_id = training["plan_id"] if training else None
        plan = plans_store.get(plan_id) if plan_id else None
        view["training_plan_id"] = plan_id
        view["training_plan_name"] = plan["name"] if plan else None
        view["training_status"] = training["status"] if training else None
        return view

    async def fake_create_booking(conn, *, listing_id, coach_user_id, athlete_user_id, starts_at, duration_minutes, format, price_per_session, currency, athlete_notes=None):
        if any(
            b["coach_user_id"] == coach_user_id and b["starts_at"] == starts_at and b["status"] in ("pending", "confirmed")
            for b in bookings_store.values()
        ):
            return None
        booking_id = uuid4()
        listing = listings_store.get(listing_id, {})
        athlete = _find_user_by_id(athlete_user_id)
        athlete_full_name = (athlete["first_name"] if athlete else "") + (
            f" {athlete['last_name']}" if athlete and athlete.get("last_name") else ""
        )
        record = {
            "id": booking_id,
            "coach_user_id": coach_user_id,
            "coach_full_name": coach_store[coach_user_id]["full_name"],
            "listing_id": listing_id,
            "listing_title": listing.get("title"),
            "athlete_user_id": athlete_user_id,
            "athlete_full_name": athlete_full_name,
            "athlete_notes": athlete_notes,
            "starts_at": starts_at,
            "duration_minutes": duration_minutes,
            "format": format,
            "price_per_session": price_per_session,
            "currency": currency,
            "status": "pending",
            "training_id": None,
            "created_at": datetime.now(timezone.utc),
            "responded_at": None,
        }
        bookings_store[booking_id] = record
        return _booking_view(record)

    async def fake_get_booking(conn, booking_id):
        record = bookings_store.get(booking_id)
        return _booking_view(record) if record else None

    async def fake_list_for_athlete(conn, athlete_user_id):
        items = [_booking_view(b) for b in bookings_store.values() if b["athlete_user_id"] == athlete_user_id]
        return sorted(items, key=lambda b: b["starts_at"], reverse=True)

    async def fake_list_for_coach(conn, coach_user_id):
        items = [
            _booking_view(b) for b in bookings_store.values() if b["coach_user_id"] == coach_user_id and b["status"] != "pending"
        ]
        return sorted(items, key=lambda b: b["starts_at"], reverse=True)

    async def fake_confirm_booking(conn, *, booking_id, coach_user_id):
        record = bookings_store.get(booking_id)
        if record is None or record["coach_user_id"] != coach_user_id or record["status"] != "pending":
            return None
        if record["starts_at"] <= session_time.wall_now():
            return None
        listing = listings_store.get(record.get("listing_id"), {})
        training = await trainings_module.create_training(
            conn,
            record["athlete_user_id"],
            type="personal",
            training_date=record["starts_at"].date(),
            start_time=record["starts_at"].time(),
            duration_minutes=record["duration_minutes"],
            location=listing.get("location") if record["format"] == "offline" else "Онлайн",
            description="Бронирование тренера через маркетплейс",
        )
        record["status"] = "confirmed"
        record["training_id"] = training["id"]
        record["responded_at"] = datetime.now(timezone.utc)
        return _booking_view(record)

    async def fake_decline_booking(conn, *, booking_id, coach_user_id):
        record = bookings_store.get(booking_id)
        if record is None or record["coach_user_id"] != coach_user_id or record["status"] != "pending":
            return None
        record["status"] = "declined"
        record["responded_at"] = datetime.now(timezone.utc)
        return _booking_view(record)

    async def fake_list_pending_for_coach(conn, coach_user_id):
        items = sorted(
            (b for b in bookings_store.values() if b["coach_user_id"] == coach_user_id and b["status"] == "pending"),
            key=lambda b: b["created_at"],
        )
        result = []
        for b in items:
            athlete = _find_user_by_id(b["athlete_user_id"])
            full_name = (athlete["first_name"] if athlete else "") + (
                f" {athlete['last_name']}" if athlete and athlete.get("last_name") else ""
            )
            result.append(
                {
                    "id": b["id"],
                    "listing_title": b.get("listing_title"),
                    "athlete_user_id": b["athlete_user_id"],
                    "athlete_full_name": full_name,
                    "athlete_notes": b.get("athlete_notes"),
                    "athlete_rating_average": _player_rating(b["athlete_user_id"])["average"],
                    "athlete_review_count": _player_rating(b["athlete_user_id"])["count"],
                    "starts_at": b["starts_at"],
                    "duration_minutes": b["duration_minutes"],
                    "format": b["format"],
                    "price_per_session": b["price_per_session"],
                    "currency": b["currency"],
                    "created_at": b["created_at"],
                }
            )
        return result

    monkeypatch.setattr(bookings_module, "create_booking", fake_create_booking)
    monkeypatch.setattr(bookings_module, "get_booking", fake_get_booking)
    monkeypatch.setattr(bookings_module, "list_for_athlete", fake_list_for_athlete)
    monkeypatch.setattr(bookings_module, "list_for_coach", fake_list_for_coach)
    monkeypatch.setattr(bookings_module, "confirm_booking", fake_confirm_booking)
    monkeypatch.setattr(bookings_module, "decline_booking", fake_decline_booking)
    monkeypatch.setattr(bookings_module, "list_pending_for_coach", fake_list_pending_for_coach)

    async def fake_has_booking_between(conn, coach_user_id, athlete_user_id):
        return any(
            b["coach_user_id"] == coach_user_id and b["athlete_user_id"] == athlete_user_id
            for b in bookings_store.values()
        )

    monkeypatch.setattr(bookings_module, "has_booking_between", fake_has_booking_between)

    async def fake_sweep_expired(conn, *, older_than):
        expired = []
        for record in bookings_store.values():
            if record["status"] == "pending" and (
                record["created_at"] < older_than or record["starts_at"] < session_time.wall_now()
            ):
                record["status"] = "expired"
                record["responded_at"] = datetime.now(timezone.utc)
                expired.append({"id": record["id"], "athlete_user_id": record["athlete_user_id"]})
        return expired

    monkeypatch.setattr(bookings_module, "sweep_expired", fake_sweep_expired)
    # bookings_module.is_completed is a plain function — not faked, runs for real in tests.

    async def fake_get_by_booking(conn, booking_id):
        return next((dict(r) for r in reviews_store.values() if r["booking_id"] == booking_id), None)

    monkeypatch.setattr(coach_reviews_module, "get_by_booking", fake_get_by_booking)

    # Payments are tested against the real database (tests/test_payments.py); the in-memory layer has no payments.
    import app.repositories.payments as payments_module

    async def fake_payment_summary(conn, booking_id):
        return None

    monkeypatch.setattr(payments_module, "summary_for_booking", fake_payment_summary)

    # «Подобрать тренера» is tested against the real database (tests/test_match_commission.py): here nobody comes from the matching.
    import app.repositories.match_attribution as match_attribution_module

    async def fake_athlete_hidden(conn, coach_user_id, athlete_user_id):
        return False

    async def fake_claim(conn, booking):
        return None

    async def fake_has_open_first_session(conn, coach_user_id, athlete_user_id):
        return False

    monkeypatch.setattr(match_attribution_module, "athlete_hidden", fake_athlete_hidden)
    monkeypatch.setattr(match_attribution_module, "claim", fake_claim)
    monkeypatch.setattr(match_attribution_module, "has_open_first_session", fake_has_open_first_session)

    import app.repositories.earnings as earnings_module

    async def fake_confirm_session(conn, booking_id):
        return None

    monkeypatch.setattr(earnings_module, "confirm_session", fake_confirm_session)

    async def fake_create_review(conn, *, booking_id, coach_user_id, athlete_user_id, rating, text):
        if any(r["booking_id"] == booking_id for r in reviews_store.values()):
            # Mirrors the real repository's asyncpg.UniqueViolationError ->
            # None behavior for the coach_reviews.booking_id UNIQUE
            # constraint, so tests can simulate the race where a second
            # create_review call for the same booking loses.
            return None
        review_id = uuid4()
        record = {
            "id": review_id,
            "booking_id": booking_id,
            "coach_user_id": coach_user_id,
            "athlete_user_id": athlete_user_id,
            "rating": rating,
            "text": text,
            "created_at": datetime.now(timezone.utc),
        }
        reviews_store[review_id] = record
        return {"id": review_id, "booking_id": booking_id, "rating": rating, "text": text}

    monkeypatch.setattr(coach_reviews_module, "create_review", fake_create_review)

    teams_store: dict = {}
    members_store: dict = {}
    invites_store: dict = {}
    requests_store: dict = {}
    blocks_store: set = set()

    async def fake_create_team(conn, creator_id, data):
        team_id = uuid4()
        now = datetime.now(timezone.utc)
        team = {
            "id": team_id,
            "name": data["name"],
            "description": data.get("description"),
            "sport": data["sport"],
            "age_category": data.get("age_category"),
            "level": data.get("level"),
            "status": "active",
            "created_by": creator_id,
            "logo_file_id": None,
            "tournaments": list(data.get("tournaments") or []),
            "home_venue": data.get("home_venue"),
            "created_at": now,
            "updated_at": now,
        }
        teams_store[team_id] = team
        members_store[(team_id, creator_id)] = {
            "team_id": team_id,
            "user_id": creator_id,
            "role": "head_coach",
            "position": None,
            "joined_at": now,
        }
        return dict(team)

    async def fake_get_team(conn, team_id):
        team = teams_store.get(team_id)
        return dict(team) if team else None

    async def fake_update_team(conn, team_id, data):
        team = teams_store[team_id]
        team.update(
            {
                "name": data["name"],
                "description": data.get("description"),
                "sport": data["sport"],
                "age_category": data.get("age_category"),
                "level": data.get("level"),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        if "tournaments" in data:
            team["tournaments"] = list(data["tournaments"] or [])
        if "home_venue" in data:
            team["home_venue"] = data["home_venue"]
        return dict(team)

    async def fake_list_my_teams(conn, user_id):
        result = []
        for (team_id, uid), member in members_store.items():
            if uid != user_id:
                continue
            team = teams_store[team_id]
            count = sum(1 for (tid, _uid), m in members_store.items() if tid == team_id and m["role"] in ("player", "captain"))
            result.append({**team, "my_role": member["role"], "members_count": count})
        return result

    async def fake_get_member(conn, team_id, user_id):
        member = members_store.get((team_id, user_id))
        return dict(member) if member else None

    async def fake_get_member_detail(conn, team_id, user_id):
        member = members_store.get((team_id, user_id))
        if member is None:
            return None
        user = _find_user_by_id(user_id)
        return {
            "user_id": user_id,
            "telegram_id": user["telegram_id"],
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "username": user["username"],
            "photo_url": user["photo_url"],
            "role": member["role"],
            "position": member["position"],
            "joined_at": member["joined_at"],
        }

    async def fake_count_members(conn, team_id):
        return sum(1 for (tid, _uid) in members_store if tid == team_id)

    async def fake_count_players(conn, team_id):
        return sum(1 for (tid, _uid), m in members_store.items() if tid == team_id and m["role"] in ("player", "captain"))

    async def fake_get_captain(conn, team_id):
        for (tid, _uid), member in members_store.items():
            if tid == team_id and member["role"] == "captain":
                return dict(member)
        return None

    async def fake_list_members(conn, team_id):
        result = []
        for (tid, uid), member in members_store.items():
            if tid != team_id:
                continue
            user = _find_user_by_id(uid)
            result.append(
                {
                    "user_id": uid,
                    "telegram_id": user["telegram_id"],
                    "first_name": user["first_name"],
                    "last_name": user["last_name"],
                    "username": user["username"],
                    "photo_url": user["photo_url"],
                    "role": member["role"],
                    "position": member["position"],
                    "joined_at": member["joined_at"],
                }
            )
        return result

    async def fake_get_player_position(conn, user_id):
        profile = player_store.get(user_id)
        return profile["position"] if profile else None

    async def fake_update_member(conn, team_id, user_id, *, role, position, position_set):
        member = members_store.get((team_id, user_id))
        if member is None:
            return None
        if role == "captain":
            for (tid, uid2), other in members_store.items():
                if tid == team_id and uid2 != user_id and other["role"] == "captain":
                    raise asyncpg.UniqueViolationError("duplicate key value violates unique constraint")
        if role is not None:
            member["role"] = role
        if position_set:
            member["position"] = position
        return dict(member)

    async def fake_remove_member(conn, team_id, user_id):
        members_store.pop((team_id, user_id), None)

    async def fake_leave_team(conn, team_id, user_id):
        member = members_store.pop((team_id, user_id), None)
        if member is None:
            return None
        if member["role"] == "head_coach":
            teams_store[team_id]["status"] = "without_coach"
        return member["role"]

    async def fake_transfer_ownership(conn, team_id, from_user_id, to_user_id):
        members_store[(team_id, from_user_id)]["role"] = "assistant_coach"
        members_store[(team_id, to_user_id)]["role"] = "head_coach"
        teams_store[team_id]["status"] = "active"

    async def fake_promote_to_head_coach(conn, team_id, user_id):
        now = datetime.now(timezone.utc)
        existing = members_store.get((team_id, user_id))
        if existing:
            existing["role"] = "head_coach"
        else:
            members_store[(team_id, user_id)] = {
                "team_id": team_id,
                "user_id": user_id,
                "role": "head_coach",
                "position": None,
                "joined_at": now,
            }
        teams_store[team_id]["status"] = "active"

    async def fake_block_member(conn, team_id, user_id, blocked_by):
        members_store.pop((team_id, user_id), None)
        blocks_store.add((team_id, user_id))

    async def fake_is_blocked(conn, team_id, user_id):
        return (team_id, user_id) in blocks_store

    async def fake_shares_team_as_coach(conn, coach_id, player_id):
        coach_team_ids = {
            tid for (tid, uid), m in members_store.items() if uid == coach_id and m["role"] in ("head_coach", "assistant_coach")
        }
        player_team_ids = {tid for (tid, uid) in members_store if uid == player_id}
        return bool(coach_team_ids & player_team_ids)

    async def fake_create_invite(conn, team_id, created_by, kind, ttl_hours):
        token = uuid4().hex
        invite_id = uuid4()
        now = datetime.now(timezone.utc)
        invite = {
            "id": invite_id,
            "team_id": team_id,
            "token": token,
            "kind": kind,
            "created_by": created_by,
            "expires_at": now + timedelta(hours=ttl_hours),
            "created_at": now,
        }
        invites_store[token] = invite
        return dict(invite)

    async def fake_list_invites(conn, team_id):
        now = datetime.now(timezone.utc)
        return [dict(inv) for inv in invites_store.values() if inv["team_id"] == team_id and inv["expires_at"] > now]

    async def fake_get_invite_by_token(conn, token):
        invite = invites_store.get(token)
        return dict(invite) if invite else None

    async def fake_get_pending_request(conn, team_id, user_id):
        for req in requests_store.values():
            if req["team_id"] == team_id and req["user_id"] == user_id and req["status"] == "pending":
                return dict(req)
        return None

    async def fake_create_join_request(conn, team_id, user_id, invite_id):
        request_id = uuid4()
        now = datetime.now(timezone.utc)
        request = {
            "id": request_id,
            "team_id": team_id,
            "user_id": user_id,
            "invite_id": invite_id,
            "status": "pending",
            "reviewed_by": None,
            "reviewed_at": None,
            "created_at": now,
        }
        requests_store[request_id] = request
        return dict(request)

    async def fake_list_pending_requests(conn, team_id):
        result = []
        for req in requests_store.values():
            if req["team_id"] != team_id or req["status"] != "pending":
                continue
            user = _find_user_by_id(req["user_id"])
            result.append(
                {
                    "id": req["id"],
                    "team_id": team_id,
                    "user_id": req["user_id"],
                    "first_name": user["first_name"],
                    "last_name": user["last_name"],
                    "username": user["username"],
                    "photo_url": user["photo_url"],
                    "status": req["status"],
                    "created_at": req["created_at"],
                }
            )
        return result

    async def fake_get_request(conn, team_id, request_id):
        req = requests_store.get(request_id)
        if req is None or req["team_id"] != team_id:
            return None
        return dict(req)

    async def fake_accept_request(conn, request_id, team_id, user_id, reviewed_by):
        count = sum(1 for (tid, _uid) in members_store if tid == team_id)
        if count >= 50:
            raise asyncpg.CheckViolationError("team already has the maximum of 50 members")
        req = requests_store[request_id]
        req["status"] = "accepted"
        req["reviewed_by"] = reviewed_by
        req["reviewed_at"] = datetime.now(timezone.utc)
        position = await fake_get_player_position(conn, user_id)
        members_store[(team_id, user_id)] = {
            "team_id": team_id,
            "user_id": user_id,
            "role": "player",
            "position": position,
            "joined_at": datetime.now(timezone.utc),
        }

    async def fake_reject_request(conn, request_id, reviewed_by):
        req = requests_store[request_id]
        req["status"] = "rejected"
        req["reviewed_by"] = reviewed_by
        req["reviewed_at"] = datetime.now(timezone.utc)

    monkeypatch.setattr(teams_module, "create_team", fake_create_team)
    monkeypatch.setattr(teams_module, "get_team", fake_get_team)
    monkeypatch.setattr(teams_module, "update_team", fake_update_team)
    monkeypatch.setattr(teams_module, "list_my_teams", fake_list_my_teams)
    monkeypatch.setattr(teams_module, "get_member", fake_get_member)
    monkeypatch.setattr(teams_module, "get_member_detail", fake_get_member_detail)
    monkeypatch.setattr(teams_module, "count_members", fake_count_members)
    monkeypatch.setattr(teams_module, "count_players", fake_count_players)
    monkeypatch.setattr(teams_module, "get_captain", fake_get_captain)
    monkeypatch.setattr(teams_module, "list_members", fake_list_members)
    monkeypatch.setattr(teams_module, "get_player_position", fake_get_player_position)
    monkeypatch.setattr(teams_module, "update_member", fake_update_member)
    monkeypatch.setattr(teams_module, "remove_member", fake_remove_member)
    monkeypatch.setattr(teams_module, "leave_team", fake_leave_team)
    monkeypatch.setattr(teams_module, "transfer_ownership", fake_transfer_ownership)
    monkeypatch.setattr(teams_module, "promote_to_head_coach", fake_promote_to_head_coach)
    monkeypatch.setattr(teams_module, "block_member", fake_block_member)
    monkeypatch.setattr(teams_module, "is_blocked", fake_is_blocked)
    monkeypatch.setattr(teams_module, "shares_team_as_coach", fake_shares_team_as_coach)
    monkeypatch.setattr(teams_module, "create_invite", fake_create_invite)
    monkeypatch.setattr(teams_module, "list_invites", fake_list_invites)
    monkeypatch.setattr(teams_module, "get_invite_by_token", fake_get_invite_by_token)
    monkeypatch.setattr(teams_module, "get_pending_request", fake_get_pending_request)
    monkeypatch.setattr(teams_module, "create_join_request", fake_create_join_request)
    monkeypatch.setattr(teams_module, "list_pending_requests", fake_list_pending_requests)
    monkeypatch.setattr(teams_module, "get_request", fake_get_request)
    monkeypatch.setattr(teams_module, "accept_request", fake_accept_request)
    monkeypatch.setattr(teams_module, "reject_request", fake_reject_request)

    files_store: dict = {}

    async def fake_create_file(conn, **fields):
        file_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {
            "id": file_id,
            "status": "ready",
            "created_at": now,
            "updated_at": now,
            "deleted_at": None,
            **fields,
        }
        files_store[file_id] = record
        return dict(record)

    async def fake_get_file(conn, file_id):
        record = files_store.get(file_id)
        if record is None or record["deleted_at"] is not None:
            return None
        return dict(record)

    async def fake_replace_team_logo(conn, team_id, new_file_id):
        old_file_id = teams_store[team_id].get("logo_file_id")
        teams_store[team_id]["logo_file_id"] = new_file_id
        if old_file_id is not None and old_file_id in files_store:
            files_store[old_file_id]["deleted_at"] = datetime.now(timezone.utc)
        return old_file_id

    async def fake_replace_listing_photo(conn, listing_id, new_file_id):
        old_file_id = listings_store[listing_id].get("photo_file_id")
        listings_store[listing_id]["photo_file_id"] = new_file_id
        if old_file_id is not None and old_file_id in files_store:
            files_store[old_file_id]["deleted_at"] = datetime.now(timezone.utc)
        return old_file_id

    async def fake_replace_listing_video(conn, listing_id, new_file_id):
        old_file_id = listings_store[listing_id].get("video_file_id")
        listings_store[listing_id]["video_file_id"] = new_file_id
        if old_file_id is not None and old_file_id in files_store:
            files_store[old_file_id]["deleted_at"] = datetime.now(timezone.utc)
        return old_file_id

    async def fake_replace_user_avatar(conn, user_id, new_file_id):
        user = _find_user_by_id(user_id)
        old_file_id = user.get("avatar_file_id") if user else None
        if user is not None:
            user["avatar_file_id"] = new_file_id
        if old_file_id is not None and old_file_id in files_store:
            files_store[old_file_id]["deleted_at"] = datetime.now(timezone.utc)
        return old_file_id

    async def fake_remove_user_avatar(conn, user_id):
        user = _find_user_by_id(user_id)
        old_file_id = user.get("avatar_file_id") if user else None
        if old_file_id is None:
            return None
        user["avatar_file_id"] = None
        if old_file_id in files_store:
            files_store[old_file_id]["deleted_at"] = datetime.now(timezone.utc)
        return old_file_id

    monkeypatch.setattr(files_module, "create_file", fake_create_file)
    monkeypatch.setattr(files_module, "get_file", fake_get_file)
    monkeypatch.setattr(files_module, "replace_team_logo", fake_replace_team_logo)
    monkeypatch.setattr(files_module, "replace_listing_photo", fake_replace_listing_photo)
    monkeypatch.setattr(files_module, "replace_listing_video", fake_replace_listing_video)
    monkeypatch.setattr(files_module, "replace_user_avatar", fake_replace_user_avatar)
    monkeypatch.setattr(files_module, "remove_user_avatar", fake_remove_user_avatar)

    profile_media_store: dict = {}

    async def fake_add_media(conn, *, user_id, file_id, media_type, caption):
        media_id = uuid4()
        existing_orders = [m["sort_order"] for m in profile_media_store.values() if m["user_id"] == user_id]
        record = {
            "id": media_id,
            "user_id": user_id,
            "file_id": file_id,
            "media_type": media_type,
            "caption": caption,
            "sort_order": (max(existing_orders) + 1) if existing_orders else 0,
            "created_at": datetime.now(timezone.utc),
            "deleted_at": None,
        }
        profile_media_store[media_id] = record
        return dict(record)

    async def fake_list_media(conn, user_id):
        items = [m for m in profile_media_store.values() if m["user_id"] == user_id and m["deleted_at"] is None]
        return [dict(m) for m in sorted(items, key=lambda m: m["sort_order"])]

    async def fake_delete_media(conn, media_id, user_id):
        record = profile_media_store.get(media_id)
        if record is None or record["user_id"] != user_id or record["deleted_at"] is not None:
            return None
        record["deleted_at"] = datetime.now(timezone.utc)
        if record["file_id"] in files_store:
            files_store[record["file_id"]]["deleted_at"] = datetime.now(timezone.utc)
        return record["file_id"]

    monkeypatch.setattr(profile_media_module, "add_media", fake_add_media)
    monkeypatch.setattr(profile_media_module, "list_media", fake_list_media)
    monkeypatch.setattr(profile_media_module, "delete_media", fake_delete_media)

    exercises_store: dict = {}
    exercise_shares_store: dict = {}  # (exercise_id, team_id) -> shared_by

    async def fake_create_exercise(conn, owner_id, **fields):
        exercise_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {
            "id": exercise_id,
            "owner_id": owner_id,
            "photo_file_id": None,
            "video_file_id": None,
            "created_at": now,
            "updated_at": now,
            **fields,
        }
        exercises_store[exercise_id] = record
        return dict(record)

    async def fake_update_exercise(conn, exercise_id, owner_id, **fields):
        record = exercises_store.get(exercise_id)
        if record is None or record["owner_id"] != owner_id:
            return None
        record.update(fields)
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_get_exercise(conn, exercise_id):
        record = exercises_store.get(exercise_id)
        return dict(record) if record else None

    async def fake_list_owned_exercises(conn, owner_id):
        return [dict(r) for r in exercises_store.values() if r["owner_id"] == owner_id]

    async def fake_list_shared_with_team(conn, team_id):
        ids = [ex_id for (ex_id, t_id) in exercise_shares_store if t_id == team_id]
        return [dict(exercises_store[ex_id]) for ex_id in ids if ex_id in exercises_store]

    async def fake_soft_delete_exercise(conn, exercise_id, owner_id):
        record = exercises_store.get(exercise_id)
        if record is None or record["owner_id"] != owner_id:
            return False
        del exercises_store[exercise_id]
        return True

    async def fake_share_with_team(conn, exercise_id, team_id, shared_by):
        exercise_shares_store[(exercise_id, team_id)] = shared_by

    async def fake_unshare_from_team(conn, exercise_id, team_id):
        exercise_shares_store.pop((exercise_id, team_id), None)

    async def fake_list_shared_team_ids(conn, exercise_id):
        return [t_id for (ex_id, t_id) in exercise_shares_store if ex_id == exercise_id]

    async def fake_list_shared_team_ids_batch(conn, exercise_ids):
        result = {ex_id: [] for ex_id in exercise_ids}
        for (ex_id, t_id) in exercise_shares_store:
            if ex_id in result:
                result[ex_id].append(t_id)
        return result

    monkeypatch.setattr(exercises_module, "create_exercise", fake_create_exercise)
    monkeypatch.setattr(exercises_module, "update_exercise", fake_update_exercise)
    monkeypatch.setattr(exercises_module, "get_exercise", fake_get_exercise)
    monkeypatch.setattr(exercises_module, "list_owned", fake_list_owned_exercises)
    monkeypatch.setattr(exercises_module, "list_shared_with_team", fake_list_shared_with_team)
    monkeypatch.setattr(exercises_module, "soft_delete", fake_soft_delete_exercise)
    monkeypatch.setattr(exercises_module, "share_with_team", fake_share_with_team)
    monkeypatch.setattr(exercises_module, "unshare_from_team", fake_unshare_from_team)
    monkeypatch.setattr(exercises_module, "list_shared_team_ids", fake_list_shared_team_ids)
    monkeypatch.setattr(exercises_module, "list_shared_team_ids_batch", fake_list_shared_team_ids_batch)

    plans_store: dict = {}
    plan_exercises_store: dict = {}
    plan_shares_store: dict = {}  # (plan_id, team_id) -> shared_by

    def _plan_exercise_view(record):
        exercise = exercises_store.get(record["exercise_id"])
        return {**record, "exercise_name": exercise["name"] if exercise else None}

    async def fake_create_plan(conn, owner_id, **fields):
        plan_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {"id": plan_id, "owner_id": owner_id, "created_at": now, "updated_at": now, **fields}
        plans_store[plan_id] = record
        return dict(record)

    async def fake_update_plan(conn, plan_id, owner_id, **fields):
        record = plans_store.get(plan_id)
        if record is None or record["owner_id"] != owner_id:
            return None
        record.update(fields)
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_get_plan(conn, plan_id):
        record = plans_store.get(plan_id)
        return dict(record) if record else None

    async def fake_list_owned_plans(conn, owner_id):
        return [dict(r) for r in plans_store.values() if r["owner_id"] == owner_id]

    async def fake_soft_delete_plan(conn, plan_id, owner_id):
        record = plans_store.get(plan_id)
        if record is None or record["owner_id"] != owner_id:
            return False
        del plans_store[plan_id]
        return True

    async def fake_duplicate_plan(conn, plan_id, owner_id):
        original = plans_store.get(plan_id)
        if original is None or original["owner_id"] != owner_id:
            return None
        new_id = uuid4()
        now = datetime.now(timezone.utc)
        new_plan = {
            **original,
            "id": new_id,
            "name": f"{original['name']} (копия)",
            "created_at": now,
            "updated_at": now,
        }
        plans_store[new_id] = new_plan
        for pe in list(plan_exercises_store.values()):
            if pe["plan_id"] == plan_id:
                new_pe_id = uuid4()
                plan_exercises_store[new_pe_id] = {**pe, "id": new_pe_id, "plan_id": new_id}
        return dict(new_plan)

    async def fake_list_plan_exercises(conn, plan_id):
        items = [_plan_exercise_view(r) for r in plan_exercises_store.values() if r["plan_id"] == plan_id]
        return sorted(items, key=lambda r: (r["section"], r["order_index"]))

    async def fake_add_plan_exercise(conn, plan_id, **fields):
        pe_id = uuid4()
        record = {"id": pe_id, "plan_id": plan_id, **fields}
        plan_exercises_store[pe_id] = record
        return _plan_exercise_view(record)

    async def fake_update_plan_exercise(conn, plan_exercise_id, plan_id, **fields):
        record = plan_exercises_store.get(plan_exercise_id)
        if record is None or record["plan_id"] != plan_id:
            return None
        record.update(fields)
        return _plan_exercise_view(record)

    async def fake_remove_plan_exercise(conn, plan_exercise_id, plan_id):
        record = plan_exercises_store.get(plan_exercise_id)
        if record is None or record["plan_id"] != plan_id:
            return False
        del plan_exercises_store[plan_exercise_id]
        return True

    async def fake_share_plan_with_team(conn, plan_id, team_id, shared_by):
        plan_shares_store[(plan_id, team_id)] = shared_by

    async def fake_unshare_plan_from_team(conn, plan_id, team_id):
        plan_shares_store.pop((plan_id, team_id), None)

    async def fake_list_plan_shared_team_ids(conn, plan_id):
        return [t_id for (p_id, t_id) in plan_shares_store if p_id == plan_id]

    async def fake_list_plan_shared_team_ids_batch(conn, plan_ids):
        result = {p_id: [] for p_id in plan_ids}
        for (p_id, t_id) in plan_shares_store:
            if p_id in result:
                result[p_id].append(t_id)
        return result

    async def fake_list_plans_shared_with_team(conn, team_id):
        ids = [p_id for (p_id, t_id) in plan_shares_store if t_id == team_id]
        return [dict(plans_store[p_id]) for p_id in ids if p_id in plans_store]

    monkeypatch.setattr(plans_module, "create_plan", fake_create_plan)
    monkeypatch.setattr(plans_module, "update_plan", fake_update_plan)
    monkeypatch.setattr(plans_module, "get_plan", fake_get_plan)
    monkeypatch.setattr(plans_module, "list_owned", fake_list_owned_plans)
    monkeypatch.setattr(plans_module, "soft_delete", fake_soft_delete_plan)
    monkeypatch.setattr(plans_module, "duplicate_plan", fake_duplicate_plan)
    monkeypatch.setattr(plans_module, "list_plan_exercises", fake_list_plan_exercises)
    monkeypatch.setattr(plans_module, "add_plan_exercise", fake_add_plan_exercise)
    monkeypatch.setattr(plans_module, "update_plan_exercise", fake_update_plan_exercise)
    monkeypatch.setattr(plans_module, "remove_plan_exercise", fake_remove_plan_exercise)
    monkeypatch.setattr(plans_module, "share_with_team", fake_share_plan_with_team)
    monkeypatch.setattr(plans_module, "unshare_from_team", fake_unshare_plan_from_team)
    monkeypatch.setattr(plans_module, "list_shared_team_ids", fake_list_plan_shared_team_ids)
    monkeypatch.setattr(plans_module, "list_shared_team_ids_batch", fake_list_plan_shared_team_ids_batch)
    monkeypatch.setattr(plans_module, "list_shared_with_team", fake_list_plans_shared_with_team)

    trainings_store: dict = {}
    attendance_store: dict = {}  # (training_id, user_id) -> dict

    def _user_by_id(user_id):
        for u in users_store.values():
            if u["id"] == user_id:
                return u
        return None

    def _attendance_view(training_id, user_id, record):
        user = _user_by_id(user_id)
        return {
            "training_id": training_id,
            "user_id": user_id,
            "telegram_id": user["telegram_id"] if user else 0,
            "first_name": user["first_name"] if user else "",
            "last_name": user.get("last_name") if user else None,
            "photo_url": user.get("photo_url") if user else None,
            "status": record["status"],
            "marked_by": record["marked_by"],
            "marked_at": record["marked_at"],
        }

    async def fake_create_training(conn, created_by, **fields):
        training_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {
            "id": training_id,
            "created_by": created_by,
            # Nullable columns with no DB default — mirror what a real INSERT
            # that omits them returns via RETURNING (NULL), so callers that
            # only pass a subset of fields (e.g. bookings_repo.create_booking
            # for a personal training) get a fully-shaped record just like
            # against real Postgres.
            "team_id": None,
            "plan_id": None,
            "reminder_minutes_before": None,
            "responsible_user_id": None,
            "status": "scheduled",
            "recurrence_group_id": None,
            "created_at": now,
            "updated_at": now,
            **fields,
        }
        trainings_store[training_id] = record
        return dict(record)

    async def fake_create_recurring_series(conn, created_by, dates, **fields):
        group_id = uuid4()
        created = []
        for training_date in dates:
            record = await fake_create_training(
                conn, created_by, training_date=training_date, recurrence_group_id=group_id, **fields
            )
            created.append(record)
        return created

    async def fake_get_training(conn, training_id):
        record = trainings_store.get(training_id)
        return dict(record) if record else None

    async def fake_has_training_with_plan(conn, plan_id, created_by):
        return any(
            r.get("plan_id") == plan_id and r["created_by"] == created_by for r in trainings_store.values()
        )

    async def fake_update_training(conn, training_id, **fields):
        record = trainings_store.get(training_id)
        if record is None:
            return None
        record.update(fields)
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_soft_delete_training(conn, training_id):
        if training_id in trainings_store:
            del trainings_store[training_id]
            return True
        return False

    async def fake_cancel_series(conn, recurrence_group_id):
        count = 0
        for record in trainings_store.values():
            if record.get("recurrence_group_id") == recurrence_group_id and record["status"] != "cancelled":
                record["status"] = "cancelled"
                count += 1
        return count

    def _sort_upcoming_first(records):
        today = session_time.wall_today()
        # Upcoming trainings ascending (soonest first), then past ones descending (most recent first).
        upcoming = sorted((r for r in records if r["training_date"] >= today), key=lambda r: (r["training_date"], r["start_time"]))
        past = sorted((r for r in records if r["training_date"] < today), key=lambda r: (r["training_date"], r["start_time"]), reverse=True)
        return upcoming + past

    async def fake_list_team_trainings(conn, team_id):
        records = [dict(r) for r in trainings_store.values() if r.get("team_id") == team_id]
        return _sort_upcoming_first(records)

    async def fake_list_personal_trainings(conn, owner_id):
        records = [
            dict(r) for r in trainings_store.values() if r.get("type") == "personal" and r["created_by"] == owner_id
        ]
        return _sort_upcoming_first(records)

    async def fake_ensure_attendance_initialized(conn, training_id, team_id):
        for (team_key, user_key), member in list(members_store.items()):
            if team_key != team_id or member["role"] not in ("player", "captain"):
                continue
            if (training_id, user_key) not in attendance_store:
                attendance_store[(training_id, user_key)] = {
                    "status": "present",
                    "marked_by": None,
                    "marked_at": datetime.now(timezone.utc),
                }

    async def fake_list_attendance(conn, training_id):
        team_id = (trainings_store.get(training_id) or {}).get("team_id")
        return [
            _attendance_view(t_id, u_id, record)
            for (t_id, u_id), record in attendance_store.items()
            if t_id == training_id and members_store.get((team_id, u_id), {"role": "player"})["role"] in ("player", "captain")
        ]

    async def fake_get_attendance_for_user(conn, training_id, user_id):
        record = attendance_store.get((training_id, user_id))
        return _attendance_view(training_id, user_id, record) if record else None

    async def fake_set_attendance_status(conn, training_id, user_id, status, marked_by):
        record = attendance_store.get((training_id, user_id))
        if record is None:
            return None
        record["status"] = status
        record["marked_by"] = marked_by
        record["marked_at"] = datetime.now(timezone.utc)
        return _attendance_view(training_id, user_id, record)

    async def fake_list_recurrence_group(conn, recurrence_group_id):
        return [dict(r) for r in trainings_store.values() if r.get("recurrence_group_id") == recurrence_group_id]

    async def fake_list_calendar_trainings(conn, user_id, date_from, date_to):
        my_team_ids = {tid for (tid, uid) in members_store if uid == user_id}
        result = []
        for record in trainings_store.values():
            if not (date_from <= record["training_date"] <= date_to):
                continue
            booking = next(
                (
                    b
                    for b in bookings_store.values()
                    if b.get("training_id") == record["id"]
                    and b["coach_user_id"] == user_id
                    and b["status"] == "confirmed"
                ),
                None,
            )
            own_booking = next(
                (
                    b
                    for b in bookings_store.values()
                    if b.get("training_id") == record["id"]
                    and b["athlete_user_id"] == user_id
                    and b["status"] == "confirmed"
                ),
                None,
            )
            if booking is not None:
                pass
            elif record["type"] == "personal":
                if record["created_by"] != user_id:
                    continue
            elif record.get("team_id") not in my_team_ids:
                continue
            team = teams_store.get(record.get("team_id"))
            result.append(
                {
                    "booked_athlete_name": "Booked Athlete" if booking is not None else None,
                    "is_booked_with_coach": own_booking is not None,
                    "booked_coach_name": coach_store[own_booking["coach_user_id"]]["full_name"] if own_booking is not None else None,
                    "id": record["id"],
                    "type": record["type"],
                    "training_date": record["training_date"],
                    "start_time": record["start_time"],
                    "status": record["status"],
                    "team_id": record.get("team_id"),
                    "team_name": team["name"] if team else None,
                    "description": record.get("description"),
                }
            )
        return sorted(result, key=lambda r: (r["training_date"], r["start_time"]))

    def _held(record) -> bool:
        # Mirrors repositories.trainings.HELD: marked completed counts at once (even for a future
        # date); an unmarked one counts once its day has come; a cancelled one never counts.
        return record["status"] == "completed" or (record["status"] == "scheduled" and record["training_date"] <= session_time.wall_today())

    def _upcoming(record) -> bool:
        return record["status"] == "scheduled" and record["training_date"] > session_time.wall_today()

    async def fake_count_team_trainings_summary(conn, team_id):
        completed = upcoming = independent = 0
        for r in trainings_store.values():
            if r.get("team_id") != team_id or r.get("type") not in ("team", "independent"):
                continue
            completed += _held(r)
            upcoming += _upcoming(r)
            if r["type"] == "independent" and r["status"] != "cancelled":
                independent += 1
        return {"completed": completed, "upcoming": upcoming, "independent": independent}

    async def fake_initialize_held_attendance(conn):
        added = 0
        for training in trainings_store.values():
            if training.get("type") not in ("team", "independent") or not _held(training):
                continue
            for (team_key, user_key), member in list(members_store.items()):
                if member["role"] not in ("player", "captain"):
                    continue
                if team_key == training.get("team_id") and (training["id"], user_key) not in attendance_store:
                    attendance_store[(training["id"], user_key)] = {
                        "status": "present", "marked_by": None, "marked_at": datetime.now(timezone.utc)}
                    added += 1
        return added

    async def fake_team_player_attendance(conn, team_id):
        today = date.today()
        result = []
        for (tid, uid), member in members_store.items():
            if tid != team_id or member["role"] not in ("player", "captain"):
                continue
            user = _user_by_id(uid)
            present = absent = 0
            for (t_id, u_id), record in attendance_store.items():
                if u_id != uid:
                    continue
                training = trainings_store.get(t_id)
                if training is None or training.get("team_id") != team_id or training.get("type") not in ("team", "independent"):
                    continue
                if not _held(training):
                    continue
                if record["status"] == "present":
                    present += 1
                elif record["status"] == "absent":
                    absent += 1
            result.append(
                {
                    "user_id": uid,
                    "first_name": user["first_name"] if user else "",
                    "last_name": user.get("last_name") if user else None,
                    "present_count": present,
                    "absent_count": absent,
                }
            )
        return result

    async def fake_player_attendance_summary(conn, user_id):
        today = date.today()
        present = total = minutes = 0
        for (t_id, u_id), record in attendance_store.items():
            if u_id != user_id:
                continue
            training = trainings_store.get(t_id)
            if training is None or training.get("type") not in ("team", "independent"):
                continue
            if not _held(training):
                continue
            total += 1
            if record["status"] == "present":
                present += 1
                minutes += training.get("duration_minutes", 0)
        return {"present_count": present, "total_count": total, "minutes_present": minutes}

    async def fake_player_training_counts(conn, user_id):
        today = date.today()
        count = minutes = 0
        for r in trainings_store.values():
            if r.get("type") == "personal" and r["created_by"] == user_id and _held(r):
                count += 1
                minutes += r.get("duration_minutes", 0)
        return {"personal_count": count, "personal_minutes": minutes}

    async def fake_player_attendance_history(conn, user_id):
        today = date.today()
        rows = []
        for (t_id, u_id), record in attendance_store.items():
            if u_id != user_id:
                continue
            training = trainings_store.get(t_id)
            if training is None or training.get("type") not in ("team", "independent") or not _held(training):
                continue
            rows.append(
                {"status": record["status"], "training_date": training["training_date"], "start_time": training["start_time"]}
            )
        rows.sort(key=lambda r: (r["training_date"], r["start_time"]), reverse=True)
        return rows

    monkeypatch.setattr(trainings_module, "create_training", fake_create_training)
    monkeypatch.setattr(trainings_module, "create_recurring_series", fake_create_recurring_series)
    monkeypatch.setattr(trainings_module, "get_training", fake_get_training)
    monkeypatch.setattr(trainings_module, "has_training_with_plan", fake_has_training_with_plan)
    monkeypatch.setattr(trainings_module, "update_training", fake_update_training)
    monkeypatch.setattr(trainings_module, "soft_delete", fake_soft_delete_training)
    monkeypatch.setattr(trainings_module, "cancel_series", fake_cancel_series)
    monkeypatch.setattr(trainings_module, "list_recurrence_group", fake_list_recurrence_group)
    monkeypatch.setattr(trainings_module, "list_team_trainings", fake_list_team_trainings)
    monkeypatch.setattr(trainings_module, "list_personal_trainings", fake_list_personal_trainings)
    async def fake_is_booked_coach(conn, training_id, user_id):
        return any(
            b.get("training_id") == training_id and b["coach_user_id"] == user_id and b["status"] == "confirmed"
            for b in bookings_store.values()
        )

    monkeypatch.setattr(trainings_module, "list_calendar_trainings", fake_list_calendar_trainings)
    monkeypatch.setattr(trainings_module, "is_booked_coach", fake_is_booked_coach)
    monkeypatch.setattr(trainings_module, "count_team_trainings_summary", fake_count_team_trainings_summary)
    monkeypatch.setattr(trainings_module, "team_player_attendance", fake_team_player_attendance)
    monkeypatch.setattr(trainings_module, "player_attendance_summary", fake_player_attendance_summary)
    monkeypatch.setattr(trainings_module, "player_training_counts", fake_player_training_counts)
    monkeypatch.setattr(trainings_module, "player_attendance_history", fake_player_attendance_history)
    monkeypatch.setattr(trainings_module, "ensure_attendance_initialized", fake_ensure_attendance_initialized)
    monkeypatch.setattr(trainings_module, "initialize_held_attendance", fake_initialize_held_attendance)
    monkeypatch.setattr(trainings_module, "list_attendance", fake_list_attendance)
    monkeypatch.setattr(trainings_module, "get_attendance_for_user", fake_get_attendance_for_user)
    monkeypatch.setattr(trainings_module, "set_attendance_status", fake_set_attendance_status)

    training_feedback_store: dict = {}  # (training_id, user_id) -> dict

    async def fake_get_feedback(conn, training_id, user_id):
        record = training_feedback_store.get((training_id, user_id))
        return dict(record) if record else None

    async def fake_upsert_feedback(conn, training_id, user_id, *, wellbeing, difficulty, comment, team_rating=None):
        now = datetime.now(timezone.utc)
        record = {
            "training_id": training_id, "user_id": user_id,
            "wellbeing": wellbeing, "difficulty": difficulty, "comment": comment, "team_rating": team_rating,
            "skipped": False, "created_at": now,
        }
        training_feedback_store[(training_id, user_id)] = record
        return dict(record)

    async def fake_mark_skipped(conn, training_id, user_id):
        existing = training_feedback_store.get((training_id, user_id))
        record = dict(existing) if existing else {
            "training_id": training_id, "user_id": user_id,
            "wellbeing": None, "difficulty": None, "comment": None, "team_rating": None,
            "created_at": datetime.now(timezone.utc),
        }
        record["skipped"] = True
        training_feedback_store[(training_id, user_id)] = record
        return dict(record)

    monkeypatch.setattr(training_feedback_module, "get_feedback", fake_get_feedback)
    monkeypatch.setattr(training_feedback_module, "upsert_feedback", fake_upsert_feedback)
    monkeypatch.setattr(training_feedback_module, "mark_skipped", fake_mark_skipped)

    workouts_store: dict = {}  # (training_id, user_id) -> dict

    async def fake_get_workout(conn, training_id, user_id):
        record = workouts_store.get((training_id, user_id))
        return dict(record) if record else None

    async def fake_upsert_workout(conn, training_id, user_id, *, data, started_at, finished_at):
        record = {"training_id": training_id, "started_at": started_at, "finished_at": finished_at, "updated_at": datetime.now(timezone.utc), **data}
        workouts_store[(training_id, user_id)] = record
        return dict(record)

    monkeypatch.setattr(training_workouts_module, "get_workout", fake_get_workout)
    monkeypatch.setattr(training_workouts_module, "upsert_workout", fake_upsert_workout)

    async def fake_list_training_history(conn, user_id):
        rows = []
        for training in trainings_store.values():
            if training.get("created_by") != user_id or training.get("type") != "personal" or training.get("deleted_at"):
                continue
            workout = workouts_store.get((training["id"], user_id))
            rows.append({
                "training_date": training["training_date"], "start_time": training["start_time"],
                "duration_minutes": training["duration_minutes"], "status": training["status"],
                "workout_data": {"exercises": workout["exercises"]} if workout else None,
                "workout_finished_at": workout.get("finished_at") if workout else None,
            })
        return rows

    monkeypatch.setattr(personal_stats_module, "list_training_history", fake_list_training_history)

    reports_store: dict = {}  # training_id -> dict

    async def fake_upsert_report(conn, training_id, submitted_by, text_report):
        now = datetime.now(timezone.utc)
        existing = reports_store.get(training_id)
        record = {
            "training_id": training_id,
            "submitted_by": submitted_by,
            "text_report": text_report,
            "photo_file_id": existing["photo_file_id"] if existing else None,
            "video_file_id": existing["video_file_id"] if existing else None,
            "status": "pending",
            "coach_comment": None,
            "reviewed_by": None,
            "reviewed_at": None,
            "created_at": existing["created_at"] if existing else now,
            "updated_at": now,
        }
        reports_store[training_id] = record
        return dict(record)

    async def fake_get_report(conn, training_id):
        record = reports_store.get(training_id)
        return dict(record) if record else None

    async def fake_set_report_photo(conn, training_id, file_id):
        record = reports_store.get(training_id)
        if record is None:
            return None
        record["photo_file_id"] = file_id
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_set_report_video(conn, training_id, file_id):
        record = reports_store.get(training_id)
        if record is None:
            return None
        record["video_file_id"] = file_id
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_review_report(conn, training_id, reviewed_by, status, coach_comment):
        record = reports_store.get(training_id)
        if record is None:
            return None
        record["status"] = status
        record["coach_comment"] = coach_comment
        record["reviewed_by"] = reviewed_by
        record["reviewed_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_report_coach_comments(conn, user_id, limit=20):
        result = []
        for record in reports_store.values():
            if record["submitted_by"] != user_id or not record.get("coach_comment"):
                continue
            result.append(
                {"context": "Отчёт о тренировке", "comment": record["coach_comment"], "commented_at": record.get("reviewed_at")}
            )
        result.sort(key=lambda c: c["commented_at"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        return result[:limit]

    async def fake_list_recent_team_reports(conn, team_id, limit=10):
        result = []
        for record in reports_store.values():
            training = trainings_store.get(record["training_id"])
            if training is None or training.get("team_id") != team_id:
                continue
            result.append({"training_date": training["training_date"], "text_report": record["text_report"]})
        result.sort(key=lambda r: r["training_date"], reverse=True)
        return result[:limit]

    monkeypatch.setattr(reports_module, "upsert_report", fake_upsert_report)
    monkeypatch.setattr(reports_module, "get_report", fake_get_report)
    monkeypatch.setattr(reports_module, "set_photo", fake_set_report_photo)
    monkeypatch.setattr(reports_module, "set_video", fake_set_report_video)
    monkeypatch.setattr(reports_module, "review_report", fake_review_report)
    monkeypatch.setattr(reports_module, "list_recent_team_reports", fake_list_recent_team_reports)
    monkeypatch.setattr(reports_module, "player_coach_comments", fake_report_coach_comments)

    tasks_store: dict = {}
    task_exercises_store: dict = {}
    task_assignments_store: dict = {}  # (task_id, user_id) -> dict

    def _assignment_view(record):
        task = tasks_store.get(record["task_id"])
        team_id = task["team_id"] if task else None
        user = _user_by_id(record["user_id"])
        member = members_store.get((team_id, record["user_id"])) if team_id else None
        return {
            "id": record["id"],
            "task_id": record["task_id"],
            "user_id": record["user_id"],
            "telegram_id": user["telegram_id"] if user else 0,
            "first_name": user["first_name"] if user else "",
            "last_name": user.get("last_name") if user else None,
            "photo_url": user.get("photo_url") if user else None,
            "position": member["position"] if member else None,
            "status": record["status"],
            "comment": record.get("comment"),
            "photo_file_id": record.get("photo_file_id"),
            "video_file_id": record.get("video_file_id"),
            "sets": record.get("sets"),
            "reps": record.get("reps"),
            "duration_minutes": record.get("duration_minutes"),
            "metric_value": record.get("metric_value"),
            "difficulty": record.get("difficulty"),
            "wellbeing": record.get("wellbeing"),
            "coach_comment": record.get("coach_comment"),
            "reviewed_by": record.get("reviewed_by"),
            "reviewed_at": record.get("reviewed_at"),
            "viewed_at": record.get("viewed_at"),
            "submitted_at": record.get("submitted_at"),
            "created_at": record["created_at"],
            "updated_at": record["updated_at"],
        }

    _TASK_VIEW_FIELDS = (
        "team_id", "created_by", "title", "description", "plan_id", "deadline",
        "metric_name", "metric_unit", "metric_target",
        "require_comment", "require_photo", "require_video", "require_sets_reps",
        "require_duration", "require_metric_value", "require_difficulty", "require_wellbeing",
        "target_type", "target_position", "target_training_id",
    )

    def _task_view(task):
        view = {"id": task["id"]}
        for field in _TASK_VIEW_FIELDS:
            view[field] = task.get(field)
        view["created_at"] = task["created_at"]
        view["updated_at"] = task["updated_at"]
        return view

    async def fake_create_task(conn, team_id, created_by, **fields):
        task_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {"id": task_id, "team_id": team_id, "created_by": created_by, "created_at": now, "updated_at": now, **fields}
        tasks_store[task_id] = record
        return dict(record)

    async def fake_get_task(conn, task_id):
        record = tasks_store.get(task_id)
        return dict(record) if record else None

    async def fake_update_task(conn, task_id, **fields):
        record = tasks_store.get(task_id)
        if record is None:
            return None
        record.update(fields)
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_soft_delete_task(conn, task_id):
        if task_id in tasks_store:
            del tasks_store[task_id]
            return True
        return False

    async def fake_list_team_tasks(conn, team_id):
        return [dict(r) for r in tasks_store.values() if r["team_id"] == team_id]

    async def fake_set_task_exercises(conn, task_id, exercise_ids):
        for te_id in [k for k, v in task_exercises_store.items() if v["task_id"] == task_id]:
            del task_exercises_store[te_id]
        for index, exercise_id in enumerate(exercise_ids):
            te_id = uuid4()
            task_exercises_store[te_id] = {
                "id": te_id, "task_id": task_id, "exercise_id": exercise_id, "order_index": index
            }

    async def fake_list_task_exercises(conn, task_id):
        items = sorted(
            (v for v in task_exercises_store.values() if v["task_id"] == task_id),
            key=lambda r: r["order_index"],
        )
        result = []
        for item in items:
            exercise = exercises_store.get(item["exercise_id"])
            result.append({**item, "exercise_name": exercise["name"] if exercise else None})
        return result

    async def fake_bulk_create_assignments(conn, task_id, user_ids):
        now = datetime.now(timezone.utc)
        for user_id in user_ids:
            key = (task_id, user_id)
            if key in task_assignments_store:
                continue
            task_assignments_store[key] = {
                "id": uuid4(), "task_id": task_id, "user_id": user_id, "status": "assigned",
                "comment": None, "photo_file_id": None, "video_file_id": None,
                "sets": None, "reps": None, "duration_minutes": None, "metric_value": None,
                "difficulty": None, "wellbeing": None, "coach_comment": None,
                "reviewed_by": None, "reviewed_at": None, "viewed_at": None, "submitted_at": None,
                "created_at": now, "updated_at": now,
            }

    async def fake_get_assignment(conn, task_id, user_id):
        record = task_assignments_store.get((task_id, user_id))
        return _assignment_view(record) if record else None

    async def fake_list_assignments(conn, task_id):
        return [
            _assignment_view(r) for (t_id, _uid), r in task_assignments_store.items() if t_id == task_id
        ]

    async def fake_list_assignments_for_tasks(conn, task_ids, user_id=None):
        result = {t_id: [] for t_id in task_ids}
        for (t_id, u_id), record in task_assignments_store.items():
            if t_id not in result:
                continue
            if user_id is not None and u_id != user_id:
                continue
            result[t_id].append(_assignment_view(record))
        return result

    async def fake_list_my_assignments(conn, user_id):
        result = []
        for (t_id, u_id), record in task_assignments_store.items():
            if u_id != user_id:
                continue
            task = tasks_store.get(t_id)
            if task is None:
                continue
            result.append({"assignment": _assignment_view(record), "task": _task_view(task)})
        return result

    async def fake_mark_viewed(conn, task_id, user_id):
        record = task_assignments_store.get((task_id, user_id))
        if record and record["status"] == "assigned":
            record["status"] = "viewed"
            record["viewed_at"] = datetime.now(timezone.utc)
            record["updated_at"] = datetime.now(timezone.utc)
        return _assignment_view(record) if record else None

    async def fake_start_assignment(conn, task_id, user_id):
        record = task_assignments_store.get((task_id, user_id))
        if record is None or record["status"] not in ("assigned", "viewed"):
            return None
        record["status"] = "in_progress"
        record["updated_at"] = datetime.now(timezone.utc)
        return _assignment_view(record)

    async def fake_submit_assignment(conn, task_id, user_id, **fields):
        record = task_assignments_store.get((task_id, user_id))
        if record is None or record["status"] == "cancelled":
            return None
        record.update(fields)
        record["status"] = "submitted"
        record["submitted_at"] = datetime.now(timezone.utc)
        record["coach_comment"] = None
        record["reviewed_by"] = None
        record["reviewed_at"] = None
        record["updated_at"] = datetime.now(timezone.utc)
        return _assignment_view(record)

    async def fake_set_assignment_photo(conn, task_id, user_id, file_id):
        record = task_assignments_store.get((task_id, user_id))
        if record is None:
            return None
        record["photo_file_id"] = file_id
        record["updated_at"] = datetime.now(timezone.utc)
        return _assignment_view(record)

    async def fake_set_assignment_video(conn, task_id, user_id, file_id):
        record = task_assignments_store.get((task_id, user_id))
        if record is None:
            return None
        record["video_file_id"] = file_id
        record["updated_at"] = datetime.now(timezone.utc)
        return _assignment_view(record)

    async def fake_review_assignment(conn, task_id, user_id, reviewed_by, status, coach_comment):
        record = task_assignments_store.get((task_id, user_id))
        if record is None:
            return None
        record["status"] = status
        record["coach_comment"] = coach_comment
        record["reviewed_by"] = reviewed_by
        record["reviewed_at"] = datetime.now(timezone.utc)
        record["updated_at"] = datetime.now(timezone.utc)
        return _assignment_view(record)

    async def fake_cancel_open_assignments(conn, task_id):
        now = datetime.now(timezone.utc)
        for (t_id, _uid), record in task_assignments_store.items():
            if t_id == task_id and record["status"] not in ("accepted", "cancelled"):
                record["status"] = "cancelled"
                record["updated_at"] = now

    monkeypatch.setattr(tasks_module, "create_task", fake_create_task)
    monkeypatch.setattr(tasks_module, "get_task", fake_get_task)
    monkeypatch.setattr(tasks_module, "update_task", fake_update_task)
    monkeypatch.setattr(tasks_module, "soft_delete", fake_soft_delete_task)
    monkeypatch.setattr(tasks_module, "list_team_tasks", fake_list_team_tasks)
    monkeypatch.setattr(tasks_module, "set_task_exercises", fake_set_task_exercises)
    monkeypatch.setattr(tasks_module, "list_task_exercises", fake_list_task_exercises)
    monkeypatch.setattr(tasks_module, "bulk_create_assignments", fake_bulk_create_assignments)
    monkeypatch.setattr(tasks_module, "get_assignment", fake_get_assignment)
    monkeypatch.setattr(tasks_module, "list_assignments", fake_list_assignments)
    monkeypatch.setattr(tasks_module, "list_assignments_for_tasks", fake_list_assignments_for_tasks)
    monkeypatch.setattr(tasks_module, "list_my_assignments", fake_list_my_assignments)
    monkeypatch.setattr(tasks_module, "mark_viewed", fake_mark_viewed)
    monkeypatch.setattr(tasks_module, "start_assignment", fake_start_assignment)
    monkeypatch.setattr(tasks_module, "submit_assignment", fake_submit_assignment)
    monkeypatch.setattr(tasks_module, "set_assignment_photo", fake_set_assignment_photo)
    monkeypatch.setattr(tasks_module, "set_assignment_video", fake_set_assignment_video)
    monkeypatch.setattr(tasks_module, "review_assignment", fake_review_assignment)
    monkeypatch.setattr(tasks_module, "cancel_open_assignments", fake_cancel_open_assignments)

    async def fake_sweep_overdue(conn):
        now = datetime.now(timezone.utc)
        count = 0
        for record in task_assignments_store.values():
            task = tasks_store.get(record["task_id"])
            if task is None or task.get("deadline") is None:
                continue
            if task["deadline"] < now and record["status"] in ("assigned", "viewed", "in_progress"):
                record["status"] = "overdue"
                count += 1
        return count

    async def fake_list_calendar_task_deadlines(conn, user_id, date_from, date_to):
        result = []
        for record in task_assignments_store.values():
            if record["user_id"] != user_id:
                continue
            task = tasks_store.get(record["task_id"])
            if task is None or task.get("deadline") is None:
                continue
            deadline_date = task["deadline"].date()
            if not (date_from <= deadline_date <= date_to):
                continue
            team = teams_store.get(task["team_id"])
            result.append(
                {
                    "id": task["id"],
                    "title": task["title"],
                    "deadline": task["deadline"],
                    "team_id": task["team_id"],
                    "team_name": team["name"] if team else None,
                    "status": record["status"],
                }
            )
        return sorted(result, key=lambda r: r["deadline"])

    async def fake_team_task_summary(conn, team_id):
        completed = overdue = total = 0
        difficulties: list = []
        wellbeings: list = []
        for record in task_assignments_store.values():
            task = tasks_store.get(record["task_id"])
            if task is None or task.get("team_id") != team_id:
                continue
            total += 1
            if record["status"] == "accepted":
                completed += 1
            if record["status"] == "overdue":
                overdue += 1
            if record.get("difficulty") is not None:
                difficulties.append(record["difficulty"])
            if record.get("wellbeing") is not None:
                wellbeings.append(record["wellbeing"])
        return {
            "completed": completed,
            "overdue": overdue,
            "total": total,
            "avg_difficulty": sum(difficulties) / len(difficulties) if difficulties else None,
            "avg_wellbeing": sum(wellbeings) / len(wellbeings) if wellbeings else None,
        }

    async def fake_player_task_summary(conn, user_id):
        completed = overdue = total = 0
        for record in task_assignments_store.values():
            if record["user_id"] != user_id:
                continue
            total += 1
            if record["status"] == "accepted":
                completed += 1
            if record["status"] == "overdue":
                overdue += 1
        return {"completed": completed, "overdue": overdue, "total": total}

    async def fake_player_task_comments(conn, user_id, limit=20):
        result = []
        for record in task_assignments_store.values():
            if record["user_id"] != user_id or not record.get("coach_comment"):
                continue
            task = tasks_store.get(record["task_id"])
            result.append(
                {
                    "context": task["title"] if task else "",
                    "comment": record["coach_comment"],
                    "commented_at": record.get("reviewed_at"),
                }
            )
        result.sort(key=lambda c: c["commented_at"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        return result[:limit]

    monkeypatch.setattr(tasks_module, "sweep_overdue", fake_sweep_overdue)
    monkeypatch.setattr(tasks_module, "list_calendar_task_deadlines", fake_list_calendar_task_deadlines)
    monkeypatch.setattr(tasks_module, "team_task_summary", fake_team_task_summary)
    monkeypatch.setattr(tasks_module, "player_task_summary", fake_player_task_summary)
    monkeypatch.setattr(tasks_module, "player_coach_comments", fake_player_task_comments)

    templates_store: dict = {}
    template_exercises_store: dict = {}

    async def fake_create_template(conn, owner_id, **fields):
        template_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {"id": template_id, "owner_id": owner_id, "created_at": now, "updated_at": now, **fields}
        templates_store[template_id] = record
        return dict(record)

    async def fake_get_template(conn, template_id):
        record = templates_store.get(template_id)
        return dict(record) if record else None

    async def fake_update_template(conn, template_id, owner_id, **fields):
        record = templates_store.get(template_id)
        if record is None or record["owner_id"] != owner_id:
            return None
        record.update(fields)
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_list_owned_templates(conn, owner_id):
        return [dict(r) for r in templates_store.values() if r["owner_id"] == owner_id]

    async def fake_soft_delete_template(conn, template_id, owner_id):
        record = templates_store.get(template_id)
        if record is None or record["owner_id"] != owner_id:
            return False
        del templates_store[template_id]
        return True

    async def fake_set_template_exercises(conn, template_id, exercise_ids):
        for te_id in [k for k, v in template_exercises_store.items() if v["template_id"] == template_id]:
            del template_exercises_store[te_id]
        for index, exercise_id in enumerate(exercise_ids):
            te_id = uuid4()
            template_exercises_store[te_id] = {
                "id": te_id, "template_id": template_id, "exercise_id": exercise_id, "order_index": index
            }

    async def fake_list_template_exercises(conn, template_id):
        items = sorted(
            (v for v in template_exercises_store.values() if v["template_id"] == template_id),
            key=lambda r: r["order_index"],
        )
        result = []
        for item in items:
            exercise = exercises_store.get(item["exercise_id"])
            result.append({**item, "exercise_name": exercise["name"] if exercise else None})
        return result

    monkeypatch.setattr(task_templates_module, "create_template", fake_create_template)
    monkeypatch.setattr(task_templates_module, "get_template", fake_get_template)
    monkeypatch.setattr(task_templates_module, "update_template", fake_update_template)
    monkeypatch.setattr(task_templates_module, "list_owned", fake_list_owned_templates)
    monkeypatch.setattr(task_templates_module, "soft_delete", fake_soft_delete_template)
    monkeypatch.setattr(task_templates_module, "set_template_exercises", fake_set_template_exercises)
    monkeypatch.setattr(task_templates_module, "list_template_exercises", fake_list_template_exercises)

    matches_store: dict = {}
    match_roster_store: dict = {}  # (match_id, user_id) -> True

    async def fake_create_match(conn, team_id, created_by, **fields):
        match_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {
            "id": match_id, "team_id": team_id, "created_by": created_by,
            "status": "scheduled", "our_score": None, "opponent_score": None, "comment": None,
            "created_at": now, "updated_at": now, **fields,
        }
        matches_store[match_id] = record
        return dict(record)

    async def fake_get_match(conn, match_id):
        record = matches_store.get(match_id)
        return dict(record) if record else None

    async def fake_update_match(conn, match_id, **fields):
        record = matches_store.get(match_id)
        if record is None:
            return None
        record.update(fields)
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_set_match_result(conn, match_id, our_score, opponent_score, comment):
        record = matches_store.get(match_id)
        if record is None:
            return None
        record["our_score"] = our_score
        record["opponent_score"] = opponent_score
        record["comment"] = comment
        record["status"] = "completed"
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_soft_delete_match(conn, match_id):
        if match_id in matches_store:
            del matches_store[match_id]
            return True
        return False

    async def fake_list_team_matches(conn, team_id):
        records = [dict(r) for r in matches_store.values() if r["team_id"] == team_id]
        today = date.today()
        upcoming = sorted((r for r in records if r["match_date"] >= today), key=lambda r: (r["match_date"], r["start_time"]))
        past = sorted((r for r in records if r["match_date"] < today), key=lambda r: (r["match_date"], r["start_time"]), reverse=True)
        return upcoming + past

    async def fake_list_calendar_matches(conn, user_id, date_from, date_to):
        my_team_ids = {tid for (tid, uid) in members_store if uid == user_id}
        result = []
        for record in matches_store.values():
            if record["team_id"] not in my_team_ids:
                continue
            if not (date_from <= record["match_date"] <= date_to):
                continue
            team = teams_store.get(record["team_id"])
            result.append(
                {
                    "id": record["id"],
                    "opponent_name": record["opponent_name"],
                    "match_date": record["match_date"],
                    "start_time": record["start_time"],
                    "status": record["status"],
                    "team_id": record["team_id"],
                    "team_name": team["name"] if team else None,
                }
            )
        return sorted(result, key=lambda r: (r["match_date"], r["start_time"]))

    async def fake_team_match_summary(conn, team_id):
        played = wins = losses = draws = 0
        for r in matches_store.values():
            if r["team_id"] != team_id or r["status"] != "completed":
                continue
            played += 1
            if r["our_score"] > r["opponent_score"]:
                wins += 1
            elif r["our_score"] < r["opponent_score"]:
                losses += 1
            else:
                draws += 1
        return {"played": played, "wins": wins, "losses": losses, "draws": draws}

    async def fake_player_match_history(conn, user_id, limit=10):
        my_team_ids = {tid for (tid, uid) in members_store if uid == user_id}
        result = []
        for r in matches_store.values():
            if r["team_id"] not in my_team_ids or r["status"] != "completed":
                continue
            team = teams_store.get(r["team_id"])
            result.append(
                {
                    "id": r["id"],
                    "opponent_name": r["opponent_name"],
                    "match_date": r["match_date"],
                    "our_score": r["our_score"],
                    "opponent_score": r["opponent_score"],
                    "status": r["status"],
                    "team_name": team["name"] if team else None,
                }
            )
        result.sort(key=lambda r: r["match_date"], reverse=True)
        return result[:limit]

    async def fake_set_match_roster(conn, match_id, user_ids):
        for key in [k for k in match_roster_store if k[0] == match_id]:
            del match_roster_store[key]
        for user_id in user_ids:
            match_roster_store[(match_id, user_id)] = uuid4()

    async def fake_list_match_roster(conn, match_id):
        result = []
        for (m_id, u_id), roster_id in match_roster_store.items():
            if m_id != match_id:
                continue
            user = _user_by_id(u_id)
            result.append(
                {
                    "id": roster_id, "match_id": match_id, "user_id": u_id,
                    "telegram_id": user["telegram_id"] if user else 0,
                    "first_name": user["first_name"] if user else "",
                    "last_name": user.get("last_name") if user else None,
                    "photo_url": user.get("photo_url") if user else None,
                }
            )
        return sorted(result, key=lambda r: r["first_name"])

    monkeypatch.setattr(matches_module, "create_match", fake_create_match)
    monkeypatch.setattr(matches_module, "get_match", fake_get_match)
    monkeypatch.setattr(matches_module, "update_match", fake_update_match)
    monkeypatch.setattr(matches_module, "set_result", fake_set_match_result)
    monkeypatch.setattr(matches_module, "soft_delete", fake_soft_delete_match)
    monkeypatch.setattr(matches_module, "list_team_matches", fake_list_team_matches)
    monkeypatch.setattr(matches_module, "list_calendar_matches", fake_list_calendar_matches)
    monkeypatch.setattr(matches_module, "team_match_summary", fake_team_match_summary)
    monkeypatch.setattr(matches_module, "player_match_history", fake_player_match_history)
    monkeypatch.setattr(matches_module, "set_roster", fake_set_match_roster)
    monkeypatch.setattr(matches_module, "list_roster", fake_list_match_roster)

    notifications_store: dict = {}  # dedup_key -> dict
    notification_preferences_store: dict = {}  # (user_id, category) -> bool

    async def fake_create_or_reschedule(conn, *, user_id, category, title, body, entity_type, entity_id, send_at, dedup_key):
        existing = notifications_store.get(dedup_key)
        if existing is not None and existing["status"] == "sent":
            return
        now = datetime.now(timezone.utc)
        notifications_store[dedup_key] = {
            "id": existing["id"] if existing else uuid4(),
            "user_id": user_id,
            "category": category,
            "title": title,
            "body": body,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "send_at": send_at,
            "status": "pending",
            "attempts": 0,
            "last_error": None,
            "dedup_key": dedup_key,
            "created_at": existing["created_at"] if existing else now,
            "sent_at": None,
            "read_at": existing["read_at"] if existing else None,
            "next_attempt_at": None,
        }

    async def fake_cancel_pending_for_entity(conn, entity_type, entity_id):
        for record in notifications_store.values():
            if record["entity_type"] == entity_type and record["entity_id"] == entity_id and record["status"] == "pending":
                record["status"] = "cancelled"

    async def fake_list_due(conn, limit=100):
        now = datetime.now(timezone.utc)
        due = [
            r for r in notifications_store.values()
            if r["status"] == "pending" and r["send_at"] <= now
            and (r.get("next_attempt_at") is None or r["next_attempt_at"] <= now)
        ]
        return sorted(due, key=lambda r: r.get("next_attempt_at") or r["send_at"])[:limit]

    async def fake_mark_sent(conn, notification_id):
        for record in notifications_store.values():
            if record["id"] == notification_id:
                record["status"] = "sent"
                record["sent_at"] = datetime.now(timezone.utc)
                record["next_attempt_at"] = None
                record["last_error"] = None

    async def fake_mark_retry(conn, notification_id, next_attempt_at, error):
        for record in notifications_store.values():
            if record["id"] == notification_id:
                record["next_attempt_at"] = next_attempt_at
                record["attempts"] += 1
                record["last_error"] = error

    async def fake_mark_failed(conn, notification_id, error):
        for record in notifications_store.values():
            if record["id"] == notification_id:
                record["status"] = "failed"
                record["attempts"] += 1
                record["last_error"] = error

    async def fake_mark_cancelled(conn, notification_id):
        for record in notifications_store.values():
            if record["id"] == notification_id:
                record["status"] = "cancelled"

    async def fake_list_for_user(conn, user_id, limit=50):
        now = datetime.now(timezone.utc)
        items = [
            r for r in notifications_store.values()
            if r["user_id"] == user_id and r["status"] != "cancelled" and r["send_at"] <= now
        ]
        return sorted(items, key=lambda r: r["send_at"], reverse=True)[:limit]

    async def fake_mark_read(conn, notification_id, user_id):
        for record in notifications_store.values():
            if record["id"] == notification_id and record["user_id"] == user_id:
                if record["read_at"] is None:
                    record["read_at"] = datetime.now(timezone.utc)
                return dict(record)
        return None

    async def fake_mark_all_read(conn, user_id):
        now = datetime.now(timezone.utc)
        for record in notifications_store.values():
            if record["user_id"] == user_id and record["read_at"] is None:
                record["read_at"] = now

    async def fake_is_enabled(conn, user_id, category):
        return notification_preferences_store.get((user_id, category), True)

    async def fake_list_preferences(conn, user_id):
        return [
            {"category": category, "enabled": enabled}
            for (uid, category), enabled in notification_preferences_store.items()
            if uid == user_id
        ]

    async def fake_set_preference(conn, user_id, category, enabled):
        notification_preferences_store[(user_id, category)] = enabled

    monkeypatch.setattr(notifications_module, "create_or_reschedule", fake_create_or_reschedule)
    monkeypatch.setattr(notifications_module, "cancel_pending_for_entity", fake_cancel_pending_for_entity)
    monkeypatch.setattr(notifications_module, "list_due", fake_list_due)
    monkeypatch.setattr(notifications_module, "mark_sent", fake_mark_sent)
    monkeypatch.setattr(notifications_module, "mark_retry", fake_mark_retry)
    monkeypatch.setattr(notifications_module, "mark_failed", fake_mark_failed)
    monkeypatch.setattr(notifications_module, "mark_cancelled", fake_mark_cancelled)
    monkeypatch.setattr(notifications_module, "list_for_user", fake_list_for_user)
    monkeypatch.setattr(notifications_module, "mark_read", fake_mark_read)
    monkeypatch.setattr(notifications_module, "mark_all_read", fake_mark_all_read)
    monkeypatch.setattr(notifications_module, "is_enabled", fake_is_enabled)
    monkeypatch.setattr(notifications_module, "list_preferences", fake_list_preferences)
    monkeypatch.setattr(notifications_module, "set_preference", fake_set_preference)

    metrics_store: dict = {}

    async def fake_create_metric(conn, user_id, recorded_by, **fields):
        metric_id = uuid4()
        now = datetime.now(timezone.utc)
        record = {"id": metric_id, "user_id": user_id, "recorded_by": recorded_by, "created_at": now, "updated_at": now, **fields}
        metrics_store[metric_id] = record
        return dict(record)

    async def fake_get_metric(conn, metric_id):
        record = metrics_store.get(metric_id)
        return dict(record) if record else None

    async def fake_update_metric(conn, metric_id, **fields):
        record = metrics_store.get(metric_id)
        if record is None:
            return None
        record.update(fields)
        record["updated_at"] = datetime.now(timezone.utc)
        return dict(record)

    async def fake_soft_delete_metric(conn, metric_id):
        if metric_id in metrics_store:
            del metrics_store[metric_id]
            return True
        return False

    async def fake_list_metrics_for_user(conn, user_id):
        items = [dict(r) for r in metrics_store.values() if r["user_id"] == user_id]
        return sorted(items, key=lambda r: (r["recorded_date"], r["created_at"]), reverse=True)

    monkeypatch.setattr(metrics_module, "create_metric", fake_create_metric)
    monkeypatch.setattr(metrics_module, "get_metric", fake_get_metric)
    monkeypatch.setattr(metrics_module, "update_metric", fake_update_metric)
    monkeypatch.setattr(metrics_module, "soft_delete", fake_soft_delete_metric)
    monkeypatch.setattr(metrics_module, "list_for_user", fake_list_metrics_for_user)

    import app.repositories.coach_listings as coach_listings_module

    listings_store: dict = {}
    listing_availability_store: dict = {}  # listing_id -> list[window dict]
    listing_favorites: set[tuple] = set()
    listing_views: set[tuple] = set()

    async def fake_create_listing(conn, coach_user_id, *, title):
        listing_id = uuid4()
        record = {
            "id": listing_id,
            "coach_user_id": coach_user_id,
            "title": title,
            "description": None,
            "is_listed": False,
            "price_per_session": None,
            "currency": "RUB",
            "offers_online": False,
            "offers_offline": False,
            "location": None,
            "session_duration_minutes": None,
            "photo_file_id": None,
            "video_file_id": None,
            "views_count": 0,
        }
        listings_store[listing_id] = record
        return dict(record)

    async def fake_get_listing(conn, listing_id):
        record = listings_store.get(listing_id)
        return dict(record) if record else None

    async def fake_is_public(conn, listing_id):
        record = listings_store.get(listing_id)
        return bool(record and record["is_listed"] and record.get("deleted_at") is None)

    async def fake_list_for_coach(conn, coach_user_id):
        return [dict(r) for r in listings_store.values() if r["coach_user_id"] == coach_user_id]

    async def fake_update_listing(conn, listing_id, coach_user_id, **fields):
        record = listings_store.get(listing_id)
        if record is None or record["coach_user_id"] != coach_user_id:
            return None
        record.update(fields)
        return dict(record)

    async def fake_has_active_booking(conn, listing_id):
        now = datetime.now(timezone.utc)
        for b in bookings_store.values():
            if b.get("listing_id") != listing_id:
                continue
            if b["status"] == "pending":
                return True
            if b["status"] == "confirmed" and b["starts_at"] + timedelta(minutes=b["duration_minutes"]) > now:
                return True
        return False

    async def fake_soft_delete_listing(conn, listing_id, coach_user_id):
        record = listings_store.get(listing_id)
        if record is None or record["coach_user_id"] != coach_user_id:
            return False
        del listings_store[listing_id]
        return True

    async def fake_list_listing_availability(conn, listing_id):
        return sorted(
            [dict(w) for w in listing_availability_store.get(listing_id, [])],
            key=lambda w: (w["weekday"], w["start_time"]),
        )

    async def fake_replace_listing_availability(conn, listing_id, windows):
        stored = [{"id": uuid4(), **w} for w in windows]
        listing_availability_store[listing_id] = stored
        return stored

    one_off_store: dict = {}  # listing_id -> list[{id, slot_date, start_time, end_time}]

    async def fake_list_one_off_dates(conn, listing_id):
        today = session_time.wall_today()
        return sorted(
            [dict(d) for d in one_off_store.get(listing_id, []) if d["slot_date"] >= today],
            key=lambda d: (d["slot_date"], d["start_time"]),
        )

    async def fake_add_one_off_date(conn, listing_id, slot_date, start_time, end_time):
        record = {"id": uuid4(), "slot_date": slot_date, "start_time": start_time, "end_time": end_time}
        one_off_store.setdefault(listing_id, []).append(record)
        return dict(record)

    async def fake_delete_one_off_date(conn, listing_id, date_id):
        before = one_off_store.get(listing_id, [])
        after = [d for d in before if d["id"] != date_id]
        one_off_store[listing_id] = after
        return len(after) < len(before)

    monkeypatch.setattr(coach_listings_module, "list_one_off_dates", fake_list_one_off_dates)
    monkeypatch.setattr(coach_listings_module, "add_one_off_date", fake_add_one_off_date)
    monkeypatch.setattr(coach_listings_module, "delete_one_off_date", fake_delete_one_off_date)
    monkeypatch.setattr(coach_listings_module, "create_listing", fake_create_listing)
    monkeypatch.setattr(coach_listings_module, "get_listing", fake_get_listing)
    monkeypatch.setattr(coach_listings_module, "is_public", fake_is_public)
    monkeypatch.setattr(coach_listings_module, "list_for_coach", fake_list_for_coach)
    monkeypatch.setattr(coach_listings_module, "update_listing", fake_update_listing)
    monkeypatch.setattr(coach_listings_module, "has_active_booking", fake_has_active_booking)
    monkeypatch.setattr(coach_listings_module, "soft_delete_listing", fake_soft_delete_listing)
    monkeypatch.setattr(coach_listings_module, "list_availability", fake_list_listing_availability)
    monkeypatch.setattr(coach_listings_module, "replace_availability", fake_replace_listing_availability)
    # coach_listings_module.has_overlap is a plain function — not faked, runs for real in tests.

    async def fake_list_listed(conn, *, sport=None, location=None, min_price=None, max_price=None, min_rating=None, training_format=None, min_experience_years=None, viewer_user_id=None, admin_emails=(), only_favorites=False):
        cards = []
        for listing in listings_store.values():
            if not listing.get("is_listed"):
                continue
            is_favorite = (listing["id"], viewer_user_id) in listing_favorites
            if only_favorites and not is_favorite:
                continue
            profile = coach_store.get(listing["coach_user_id"])
            if profile is None:
                continue
            author = _find_user_by_id(listing["coach_user_id"])
            if (
                admin_emails
                and listing["coach_user_id"] != viewer_user_id
                and author is not None
                and author.get("email_verified_at")
                and author["email"].lower() in [e.lower() for e in admin_emails]
            ):
                continue  # administrators' test listings are shown to nobody but their author
            if sport and sport.lower() not in profile["sport"].lower():
                continue
            if location and (not listing.get("location") or location.lower() not in listing["location"].lower()):
                continue
            if min_price is not None and (listing.get("price_per_session") is None or float(listing["price_per_session"]) < float(min_price)):
                continue
            if max_price is not None and listing.get("price_per_session") is not None and float(listing["price_per_session"]) > float(max_price):
                continue
            if min_experience_years is not None and (profile.get("experience_years") or 0) < min_experience_years:
                continue
            if training_format == "online" and not listing.get("offers_online"):
                continue
            if training_format == "offline" and not listing.get("offers_offline"):
                continue
            rating = await fake_get_rating_summary(conn, listing["coach_user_id"])
            if min_rating is not None and (rating["average"] or 0) < min_rating:
                continue
            user_row = _find_user_by_id(listing["coach_user_id"])
            next_slot = await fake_listing_compute_open_slots(conn, listing["id"], session_time.wall_today(), session_time.wall_today() + timedelta(days=28))
            cards.append(
                {
                    "id": listing["id"],
                    "title": listing["title"],
                    "description": listing["description"],
                    "coach_user_id": listing["coach_user_id"],
                    "coach_full_name": profile["full_name"],
                    "coach_photo_url": user_row["photo_url"] if user_row else None,
                    "sport": profile["sport"],
                    "specialization": profile.get("specialization"),
                    "experience_years": profile.get("experience_years"),
                    "average_rating": rating["average"],
                    "review_count": rating["count"],
                    "price_per_session": listing.get("price_per_session"),
                    "currency": listing.get("currency", "RUB"),
                    "location": listing.get("location"),
                    "offers_online": listing.get("offers_online", False),
                    "offers_offline": listing.get("offers_offline", False),
                    "photo_file_id": listing.get("photo_file_id"),
                    "next_available_slot": next_slot[0]["starts_at"] if next_slot else None,
                    "views_count": listing["views_count"],
                    "is_favorite": is_favorite,
                }
            )
        return cards

    async def fake_get_public_listing(conn, listing_id, viewer_user_id=None):
        cards = await fake_list_listed(conn, viewer_user_id=viewer_user_id)
        card = next((c for c in cards if c["id"] == listing_id), None)
        if card is None:
            return None
        card = dict(card)
        listing = listings_store[listing_id]
        profile = coach_store.get(listing["coach_user_id"], {})
        card["coach_description"] = profile.get("description")
        card["session_duration_minutes"] = listing.get("session_duration_minutes")
        card["video_file_id"] = listing.get("video_file_id")
        card["availability"] = await fake_list_listing_availability(conn, listing_id)
        card["one_off_dates"] = await fake_list_one_off_dates(conn, listing_id)
        card["recent_reviews"] = await fake_list_recent_for_coach(conn, listing["coach_user_id"])
        return card

    async def fake_listing_compute_open_slots(conn, listing_id, from_date, to_date):
        listing = listings_store.get(listing_id) or {}
        duration = listing.get("session_duration_minutes")
        if not duration:
            return []
        coach_user_id = listing.get("coach_user_id")
        windows = await fake_list_listing_availability(conn, listing_id)
        booked = {
            b["starts_at"]
            for b in bookings_store.values()
            if b["coach_user_id"] == coach_user_id and b["status"] in ("pending", "confirmed")
        }
        one_off = await fake_list_one_off_dates(conn, listing_id)
        starts = set()
        day = from_date
        while day <= to_date:
            todays = [(w["start_time"], w["end_time"]) for w in windows if w["weekday"] == day.weekday()]
            todays += [(d["start_time"], d["end_time"]) for d in one_off if d["slot_date"] == day]
            for start_time, end_time in todays:
                cursor = datetime.combine(day, start_time, tzinfo=timezone.utc)
                window_end = datetime.combine(day, end_time, tzinfo=timezone.utc)
                while cursor + timedelta(minutes=duration) <= window_end:
                    if cursor not in booked and cursor > session_time.wall_now():
                        starts.add(cursor)
                    cursor += timedelta(minutes=duration)
            day += timedelta(days=1)
        return [{"starts_at": s, "duration_minutes": duration} for s in sorted(starts)]

    async def fake_list_listed_for_coach(conn, coach_user_id):
        cards = await fake_list_listed(conn)
        return [c for c in cards if c["coach_user_id"] == coach_user_id]

    monkeypatch.setattr(coach_listings_module, "list_listed", fake_list_listed)
    monkeypatch.setattr(coach_listings_module, "get_public_listing", fake_get_public_listing)
    monkeypatch.setattr(coach_listings_module, "list_listed_for_coach", fake_list_listed_for_coach)
    monkeypatch.setattr(coach_listings_module, "compute_open_slots", fake_listing_compute_open_slots)

    async def fake_count_listing_view(conn, listing_id, viewer_key):
        key = (listing_id, viewer_key, session_time.wall_today())
        if key not in listing_views:
            listing_views.add(key)
            listings_store[listing_id]["views_count"] += 1
        return listings_store[listing_id]["views_count"]

    async def fake_set_listing_favorite(conn, listing_id, user_id, favorite):
        if favorite:
            listing_favorites.add((listing_id, user_id))
        else:
            listing_favorites.discard((listing_id, user_id))

    monkeypatch.setattr(coach_listings_module, "count_view", fake_count_listing_view)
    monkeypatch.setattr(coach_listings_module, "set_favorite", fake_set_listing_favorite)

    # --- AI pre-session analysis of an athlete (consent + stored result) ----------
    import app.repositories.training_ai_analyses as analyses_module

    consent_store: dict = {}  # user_id -> bool (missing == False, the default)
    analyses_store: dict = {}  # training_id -> dict

    async def fake_get_consent(conn, user_id):
        return consent_store.get(user_id, False)

    async def fake_set_consent(conn, user_id, allowed):
        consent_store[user_id] = allowed
        return allowed

    async def fake_get_confirmed_for_training(conn, training_id, coach_user_id):
        for b in bookings_store.values():
            if b.get("training_id") == training_id and b["coach_user_id"] == coach_user_id and b["status"] == "confirmed":
                return dict(b)
        return None

    async def fake_analyses_upsert(conn, *, training_id, coach_user_id, player_user_id, analysis_json):
        record = {
            "training_id": training_id, "coach_user_id": coach_user_id, "player_user_id": player_user_id,
            "analysis_json": analysis_json, "generated_at": datetime.now(timezone.utc),
        }
        analyses_store[training_id] = record
        return dict(record)

    async def fake_analyses_get(conn, training_id, coach_user_id):
        record = analyses_store.get(training_id)
        return dict(record) if record and record["coach_user_id"] == coach_user_id else None

    async def fake_analyses_delete_for_player(conn, player_user_id):
        for key in [k for k, r in analyses_store.items() if r["player_user_id"] == player_user_id]:
            del analyses_store[key]

    async def fake_list_recent_for_player(conn, user_id, limit):
        rows = []
        for r in trainings_store.values():
            if not _held(r) or not (r["type"] == "personal" and r["created_by"] == user_id):
                continue
            rows.append(
                {
                    "training_date": r["training_date"], "type": r["type"], "status": r["status"],
                    "duration_minutes": r["duration_minutes"], "attendance_status": None,
                    "description": (r.get("description") or "")[:300],
                }
            )
        return sorted(rows, key=lambda x: x["training_date"], reverse=True)[:limit]

    async def fake_list_recent_assignments(conn, user_id, limit):
        rows = []
        for (task_id, uid), a in task_assignments_store.items():
            task = tasks_store.get(task_id)
            if uid != user_id or task is None:
                continue
            rows.append(
                {
                    "title": task["title"], "status": a["status"], "deadline": task.get("deadline"),
                    "comment": a["comment"], "difficulty": a["difficulty"], "wellbeing": a["wellbeing"],
                    "coach_comment": a["coach_comment"], "metric_value": a["metric_value"],
                    "metric_name": task.get("metric_name"), "metric_unit": task.get("metric_unit"),
                }
            )
        return rows[:limit]

    async def fake_list_recent_feedback(conn, user_id, limit):
        rows = []
        for (t_id, uid), f in training_feedback_store.items():
            training = trainings_store.get(t_id)
            if uid != user_id or training is None or f.get("skipped"):
                continue
            rows.append(
                {
                    "training_date": training["training_date"], "wellbeing": f["wellbeing"],
                    "difficulty": f["difficulty"], "comment": f["comment"],
                }
            )
        return rows[:limit]

    async def fake_list_recent_metrics(conn, user_id, since, limit):
        rows = [
            {k: r[k] for k in ("name", "unit", "value", "recorded_date", "higher_is_better")}
            for r in metrics_store.values()
            if r["user_id"] == user_id and r["recorded_date"] >= since
        ]
        return sorted(rows, key=lambda r: r["recorded_date"], reverse=True)[:limit]

    import app.repositories.bookings as bookings_module_ai
    import app.repositories.metrics as metrics_module_ai

    monkeypatch.setattr(users_module, "get_ai_analysis_consent", fake_get_consent)
    monkeypatch.setattr(users_module, "set_ai_analysis_consent", fake_set_consent)
    monkeypatch.setattr(bookings_module_ai, "get_confirmed_for_training", fake_get_confirmed_for_training)


    async def fake_has_confirmed_booking_for_training(conn, training_id):
        return False  # the in-memory world has no marketplace bookings behind trainings

    monkeypatch.setattr(bookings_module_ai, "has_confirmed_booking_for_training", fake_has_confirmed_booking_for_training)
    monkeypatch.setattr(bookings_module_ai, "is_booked_session", fake_has_confirmed_booking_for_training)

    # confirming that a booked session took place: the in-memory world records nothing (tests/test_session_confirmation.py runs on PostgreSQL)
    import app.repositories.session_codes as session_codes_module
    import app.repositories.session_confirmations as session_confirmations_module

    async def fake_nothing_recorded(conn, booking_id, *, lock=False):
        return None

    async def fake_mark_by_coach(conn, booking_id):
        return None

    monkeypatch.setattr(session_confirmations_module, "get", fake_nothing_recorded)
    monkeypatch.setattr(session_confirmations_module, "mark_by_coach", fake_mark_by_coach)
    monkeypatch.setattr(session_codes_module, "get", fake_nothing_recorded)
    monkeypatch.setattr(analyses_module, "upsert", fake_analyses_upsert)
    monkeypatch.setattr(analyses_module, "get_for_training", fake_analyses_get)
    monkeypatch.setattr(analyses_module, "delete_for_player", fake_analyses_delete_for_player)
    monkeypatch.setattr(trainings_module, "list_recent_for_player", fake_list_recent_for_player)
    monkeypatch.setattr(tasks_module, "list_recent_assignments_for_player", fake_list_recent_assignments)
    monkeypatch.setattr(training_feedback_module, "list_recent_for_user", fake_list_recent_feedback)
    monkeypatch.setattr(metrics_module_ai, "list_recent_for_user", fake_list_recent_metrics)

    # --- coach reviews of athletes ---------------------------------------------------
    import app.repositories.player_reviews as player_reviews_module

    player_reviews_store: dict = {}  # booking_id -> dict

    def _player_rating(athlete_user_id):
        ratings = [r["rating"] for r in player_reviews_store.values() if r["athlete_user_id"] == athlete_user_id]
        return {"average": (sum(ratings) / len(ratings)) if ratings else None, "count": len(ratings)}

    async def fake_pr_get_by_booking(conn, booking_id):
        r = player_reviews_store.get(booking_id)
        return {k: r[k] for k in ("id", "booking_id", "rating", "text")} if r else None

    async def fake_pr_create(conn, *, booking_id, coach_user_id, athlete_user_id, rating, text):
        if booking_id in player_reviews_store:
            return None
        record = {
            "id": uuid4(), "booking_id": booking_id, "coach_user_id": coach_user_id,
            "athlete_user_id": athlete_user_id, "rating": rating, "text": text,
            "created_at": datetime.now(timezone.utc),
        }
        player_reviews_store[booking_id] = record
        return {k: record[k] for k in ("id", "booking_id", "rating", "text")}

    async def fake_pr_summary(conn, athlete_user_id):
        return _player_rating(athlete_user_id)

    async def fake_pr_list(conn, athlete_user_id, limit=20):
        rows = [r for r in player_reviews_store.values() if r["athlete_user_id"] == athlete_user_id]
        return [
            {"id": r["id"], "coach_name": coach_store[r["coach_user_id"]]["full_name"], "rating": r["rating"],
             "text": r["text"], "created_at": r["created_at"]}
            for r in sorted(rows, key=lambda r: r["created_at"], reverse=True)[:limit]
        ]

    async def fake_get_for_coach_by_training(conn, training_id, coach_user_id):
        for b in bookings_store.values():
            if b.get("training_id") == training_id and b["coach_user_id"] == coach_user_id and b["status"] == "confirmed":
                return _booking_view(b)
        return None

    monkeypatch.setattr(player_reviews_module, "get_by_booking", fake_pr_get_by_booking)
    monkeypatch.setattr(player_reviews_module, "create_review", fake_pr_create)
    monkeypatch.setattr(player_reviews_module, "get_rating_summary", fake_pr_summary)
    monkeypatch.setattr(player_reviews_module, "list_recent_for_player", fake_pr_list)
    monkeypatch.setattr(bookings_module_ai, "get_for_coach_by_training", fake_get_for_coach_by_training)

    app = main_module.create_app()

    async def override_get_db():
        yield None

    app.dependency_overrides[deps.get_db] = override_get_db

    with TestClient(app) as test_client:
        test_client.auth_store = auth_store
        test_client.outbox = outbox
        test_client.notifications_store = notifications_store
        test_client.bookings_store = bookings_store
        test_client.ai_analyses_store = analyses_store
        test_client.player_reviews_store = player_reviews_store
        yield test_client

    get_settings.cache_clear()


@pytest.fixture
def logged_in_client(client: TestClient, login_as):
    """A `client` plus a ready-made session token for an already signed-in
    user, for tests that only care about post-login endpoints."""
    return client, login_as(900001, first_name="Test")


@pytest.fixture
def login_as(client: TestClient):
    """Creates an additional, already verified user (and a session) against
    the same `client` and its shared in-memory stores. Returns a callable:
    (user_number, first_name, username, last_name) -> session token.

    The first argument is only a stable number that makes the user's email
    (`user<number>@fixtures.example.com`) and default username unique; it is no
    identity of any kind. The token is sent as `Authorization: Bearer <token>`.
    """
    from app.security.tokens import generate_token, hash_token

    def _login(
        user_number: int,
        first_name: str = "User",
        username: str | None = None,
        last_name: str | None = None,
    ) -> str:
        if real_db.ENABLED:
            return real_db.make_user(client.real_dsn, user_number, first_name, username, last_name)
        store: FakeAuthStore = client.auth_store
        email = f"user{user_number}@fixtures.example.com"
        # Idempotent per number, like signing in again: the same person, a new session.
        record = store.find_by_email(email) or store.new_user(
            email=email,
            email_verified_at=datetime.now(timezone.utc),
            password_hash="x",  # these users never log in through the form
            first_name=first_name,
            last_name=last_name,
            username=username or f"user{user_number}",
        )
        token = generate_token()
        session_id = uuid4()
        store.sessions[session_id] = {
            "id": session_id,
            "user_id": record["id"],
            "token_hash": hash_token(token),
            "created_at": datetime.now(timezone.utc),
            "last_seen_at": datetime.now(timezone.utc),
            "expires_at": datetime.now(timezone.utc) + timedelta(days=30),
            "revoked_at": None,
            "mfa_verified_at": None,
            "user_agent": "pytest",
            "ip_address": "127.0.0.1",
        }
        return token

    return _login


_FAKE_INTERNALS = (
    "auth_store", "bookings_store", "notifications_store", "ai_analyses_store", "player_reviews_store", ".outbox",
    "asyncio.run(", "sweep_attendance(None", "caplog", "dependency_overrides", "monkeypatch.setattr", "(None,",
)


def pytest_collection_modifyitems(config, items):
    """With SAG_TEST_REAL_DB=1 the HTTP tests run against PostgreSQL; the ones that
    reach into the in-memory fakes (or patch repositories) have nothing to hook
    into there and are skipped - everything else must pass unchanged."""
    if not real_db.ENABLED:
        return
    import inspect

    skip = pytest.mark.skip(reason="reaches into the in-memory fakes; runs in the default (fake) mode")
    for item in items:
        function = getattr(item, "function", None)
        if function is None:
            continue
        def source_of(obj) -> str:
            try:
                return inspect.getsource(obj)
            except (OSError, TypeError):
                return ""

        sources = [source_of(function)]
        module = inspect.getmodule(function)
        seen: set[str] = set()
        grew = True
        while grew:  # helpers the test calls, and the helpers those call
            grew = False
            for name, helper in vars(module).items():
                if name.startswith("_") and name not in seen and inspect.isfunction(helper) and any(name in text for text in sources):
                    seen.add(name)
                    sources.append(source_of(helper))
                    grew = True
        if item.module.__name__.rsplit(".", 1)[-1].startswith(("test_auth_", "test_admin_", "test_regression_")):
            item.add_marker(skip)  # these have their own real-PostgreSQL counterparts (test_auth_postgres.py ...)
        elif any(marker in text for text in sources for marker in _FAKE_INTERNALS):
            item.add_marker(skip)
