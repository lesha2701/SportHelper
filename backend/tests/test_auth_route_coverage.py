"""A safety net over the WHOLE API: every route must refuse an anonymous
caller unless it is on the explicit list of public routes below. Adding a new
endpoint without authentication therefore fails this test until someone
consciously adds it here."""
from __future__ import annotations

import re
from uuid import uuid4

from fastapi.routing import APIRoute

# (METHOD, path template) pairs that guests may call.
PUBLIC_ROUTES = {
    # Public HTML, with all account actions delegated to authenticated API routes.
    ("GET", "/"), ("GET", "/trainers/{coach_id}"), ("GET", "/blog"),
    ("GET", "/blog/{post_id}"), ("GET", "/blog/authors/{author_id}"),
    ("GET", "/blog/{post_id}/edit"),
    # Server-rendered public marketing/catalogue documents, not account endpoints.
    ("GET", "/for-athletes"), ("GET", "/coaches/directions"),
    ("GET", "/coaches/{sport_slug}"), ("GET", "/coaches/{sport_slug}/{city_slug}"),
    ("GET", "/sitemap.xml"),
    # Contest announcements and the redacted leaderboard are public; joining,
    # winner correspondence, receipt confirmation and all admin routes remain private.
    ("GET", "/api/contests"), ("GET", "/api/contests/current"), ("GET", "/api/contests/{contest_id}"),
    # health & docs
    ("GET", "/api/health"),
    ("GET", "/api/features"),
    ("GET", "/api/app-config"),  # the minimum app version: an app that must update reads it before any sign-in (docs/mobile.md)
    ("GET", "/api/sports"),  # enabled registration options are needed before sign-in
    ("POST", "/api/payments/yookassa/webhook"),  # called by ЮKassa; it believes nothing it is told (see the payments tests)
    ("POST", "/api/webhooks/vk"),  # called by VK; group ID and callback secret are checked before processing
    # sign-up, sign-in and account recovery (these ARE the way in)
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/register-coach"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/mobile/login"), ("POST", "/api/auth/mobile/verify-email"),
    ("POST", "/api/auth/logout"),  # idempotent: nothing to end without a session
    ("POST", "/api/auth/verify-email"),
    ("POST", "/api/auth/verify-email/inspect"),
    ("POST", "/api/auth/verify-email/set-password"),
    ("POST", "/api/auth/resend-verification"),
    ("POST", "/api/auth/forgot-password"),
    ("POST", "/api/auth/reset-password"),
    ("POST", "/api/auth/confirm-email-change"),
    ("POST", "/api/auth/claim/inspect"),
    ("POST", "/api/auth/claim"),
    # the public catalogue of coaches
    ("GET", "/api/coach-listings"),
    ("GET", "/api/coach-listings/{listing_id}"),
    ("POST", "/api/coach-listings/{listing_id}/view"),  # public listings count guest views too
    ("GET", "/api/coach-listings/{listing_id}/slots"),
    ("GET", "/api/coaches/{coach_user_id}/profile"),
    ("GET", "/api/coaches/{coach_user_id}/listings"),
    ("GET", "/api/coaches/{coach_user_id}/reviews"),
    # the blog: articles are readable by guests (writing, liking, saving and so on need a session)
    ("GET", "/api/blog/authors/{author_id}"),
    ("GET", "/api/blog/featured"),
    ("GET", "/api/blog/posts"),
    ("GET", "/api/blog/posts/{post_id}"),
    ("GET", "/api/blog/posts/{post_id}/comments"),
    ("GET", "/api/blog/sports"),
    # media: the handler itself refuses anything that is not PUBLIC / a coach gallery
    ("GET", "/api/files/{file_id}"),
    ("GET", "/api/profile/media/{user_id}"),
}


def _concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", lambda _m: str(uuid4()), path)


def test_every_non_public_route_rejects_anonymous_requests(client) -> None:
    client.cookies.clear()
    checked = 0
    leaks: list[str] = []
    for route in client.app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/"):
            continue
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            if (method, route.path) in PUBLIC_ROUTES:
                continue
            checked += 1
            resp = client.request(method, _concrete(route.path), json={} if method != "GET" else None)
            if resp.status_code != 401:
                leaks.append(f"{method} {route.path} -> {resp.status_code}")
    assert checked > 100  # sanity: we really did walk the whole API
    assert not leaks, "routes reachable without authentication:\n" + "\n".join(leaks)


def test_public_routes_list_has_no_stale_entries(client) -> None:
    existing = {
        (method, route.path)
        for route in client.app.routes
        if isinstance(route, APIRoute)
        for method in route.methods
    }
    assert PUBLIC_ROUTES <= existing, PUBLIC_ROUTES - existing
