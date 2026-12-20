"""The first HTTP response is useful without JavaScript; private/hidden data stays out of SEO."""
from html.parser import HTMLParser
from xml.etree import ElementTree

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import public_discovery as web
from app.api.deps import get_settings_dep
from app.config import Settings
from app.services import coach_discovery as discovery
from tests.admin_world import Browser, world, pg, live_client, publish_listing, sql  # noqa:F401


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.links = []
        self.h1 = []
        self.title = []
        self.current = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in ("a", "link") and ("href" in values):
            self.links.append(values["href"])
        if tag in ("h1", "title"):
            self.current = tag

    def handle_endtag(self, tag):
        if tag == self.current:
            self.current = None

    def handle_data(self, data):
        if self.current == "h1":
            self.h1.append(data)
        if self.current == "title":
            self.title.append(data)


def test_athlete_landing_contains_its_content_without_a_client_app_or_database():
    app = FastAPI()
    app.include_router(web.router)
    app.dependency_overrides[get_settings_dep] = lambda: Settings(_env_file=None, APP_BASE_URL="https://sportarenaglobal.ru")
    response = TestClient(app).get("/for-athletes")
    assert response.status_code == 200
    doc = Document(response.text)
    assert len(doc.h1) > 0 and "Ваша цель." in doc.h1
    assert "Спортсменам" in ''.join(doc.title)
    assert "/coaches?match=1" in doc.links
    assert "/register?role=player" in doc.links
    assert "Результаты упражнений" in response.text
    assert '<div id="root"></div>' not in response.text


@pytest.fixture
def catalogue(world):
    coach = Browser(world.client, "coach-discovery@example.com", "Тренер", role="coach")
    listing = publish_listing(coach, "Теннис в Москве")
    return world, coach, listing


def test_populated_directions_have_unique_metadata_real_cards_and_city_navigation(catalogue):
    world, coach, listing = catalogue
    second = publish_listing(coach, "Теннис в Казани")
    sql(world.dsn, "UPDATE coach_listings SET location='Казань' WHERE id=$1::uuid", second["id"])
    sport = world.client.get("/coaches/tennis")
    city = world.client.get("/coaches/tennis/moscow")
    assert sport.status_code == city.status_code == 200
    head = world.client.head("/coaches/tennis/moscow")
    assert head.status_code == 200 and head.content == b""
    assert head.headers["content-type"].startswith("text/html")
    assert Document(sport.text).h1 == ["Тренеры по теннису"]
    assert Document(city.text).h1 == ["Тренеры по теннису в Москве"]
    assert Document(sport.text).title != Document(city.text).title
    assert f'/coaches?listing={second["id"]}' in Document(sport.text).links
    assert f'/coaches?listing={second["id"]}' not in Document(city.text).links
    assert f'/coaches?listing={listing["id"]}' in Document(city.text).links
    assert "/coaches/tennis/kazan" in Document(city.text).links
    assert "/coaches/tennis/moscow" in Document(world.client.get("/coaches/directions").text).links
    assert '<link rel="canonical"' in city.text


def test_empty_unknown_and_removed_directions_return_real_404_and_leave_sitemap(catalogue):
    world, _, listing = catalogue
    for path in ["/coaches/basketball/moscow", "/coaches/tennis/unknown", "/coaches/not-a-sport", "/coaches/tennis/kazan"]:
        response = world.client.get(path)
        assert response.status_code == 404
        assert response.headers["x-robots-tag"] == "noindex,follow"
    assert "/coaches/tennis/moscow" in world.client.get("/sitemap.xml").text
    sql(world.dsn, "UPDATE coach_listings SET is_listed=FALSE WHERE id=$1::uuid", listing["id"])
    assert world.client.get("/coaches/tennis/moscow").status_code == 404
    assert "/coaches/tennis" not in world.client.get("/sitemap.xml").text
    assert "/coaches/tennis" not in Document(world.client.get("/coaches/directions").text).links


@pytest.mark.parametrize("change", [
    "UPDATE coach_listings SET moderation_hidden_at=now() WHERE id=$1::uuid",
    "UPDATE coach_listings SET deleted_at=now() WHERE id=$1::uuid",
    "UPDATE users SET is_banned=TRUE WHERE id=(SELECT coach_user_id FROM coach_listings WHERE id=$1::uuid)",
    "UPDATE users SET deleted_at=now() WHERE id=(SELECT coach_user_id FROM coach_listings WHERE id=$1::uuid)",
    "UPDATE coach_applications SET status='pending' WHERE user_id=(SELECT coach_user_id FROM coach_listings WHERE id=$1::uuid)",
])
def test_non_public_listings_never_appear_in_html_or_sitemap(catalogue, change):
    world, _, listing = catalogue
    sql(world.dsn, change, listing["id"])
    assert world.client.get("/coaches/tennis").status_code == 404
    assert listing["id"] not in world.client.get("/coaches/directions").text
    assert "/coaches/tennis" not in world.client.get("/sitemap.xml").text


def test_admin_test_listings_are_excluded_even_for_the_signed_in_admin(world):
    publish_listing(world.admin, "Тестовое объявление администратора")
    assert world.client.get("/coaches/tennis").status_code == 404
    assert "/coaches/tennis" not in world.client.get("/sitemap.xml").text


def test_user_content_is_escaped_and_host_query_cannot_poison_canonical(catalogue):
    world, _, listing = catalogue
    sql(world.dsn, "UPDATE coach_listings SET title=$2,description=$3 WHERE id=$1::uuid", listing["id"], '<script>alert("title")</script>', '<img src=x onerror=alert(1)> & text')
    response = world.client.get("/coaches/tennis/moscow?utm_source=example", headers={"host": "untrusted.invalid"})
    assert response.status_code == 200
    assert '<script>alert' not in response.text
    assert '&lt;script&gt;' in response.text and '&lt;img' in response.text
    canonical = next(link for link in Document(response.text).links if link.startswith("http"))
    assert "untrusted.invalid" not in canonical and "utm_source" not in canonical


def test_sitemap_has_only_populated_clean_directions_and_advertising_pages(catalogue):
    world, _, _ = catalogue
    response = world.client.get("/sitemap.xml")
    assert response.status_code == 200
    root = ElementTree.fromstring(response.text)
    urls = [node.text for node in root.findall("{*}url/{*}loc")]
    assert any(url.endswith("/for-athletes") for url in urls)
    assert any(url.endswith("/coaches/tennis/moscow") for url in urls)
    assert not any("basketball" in url or "?" in url for url in urls)
    assert len(urls) == len(set(urls))


def test_city_and_sport_recognition_do_not_create_pages_from_arbitrary_addresses():
    tennis = next(s for s in discovery.SPORTS if s.slug == "tennis")
    moscow = next(c for c in discovery.CITIES if c.slug == "moscow")
    assert not discovery.sport_matches({"sport": "Настольный теннис"}, tennis)
    assert discovery.sport_matches({"sport": " ТЕННИС "}, tennis)
    assert discovery.city_matches({"location": "г. Москва, спортивный зал", "offers_offline": True}, moscow)
    assert not discovery.city_matches({"location": "Московская область", "offers_offline": True}, moscow)
    assert not discovery.city_matches({"location": "Москва", "offers_offline": False}, moscow)
    assert discovery.directions([{"sport": "Баскетбол", "location": "Зал № 2", "offers_offline": True}])[0][2] == []
