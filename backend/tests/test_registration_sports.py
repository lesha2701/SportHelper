from tests.admin_world import Browser, live_client, pg, world  # noqa: F401


def test_admin_controls_public_registration_sports(world):
    initial = world.client.get("/api/sports")
    assert initial.status_code == 200
    assert "ОФП" in initial.json() and "Падел" not in initial.json()

    player = Browser(world.client, "sports-player@example.com", "Игрок")
    assert player.call("PUT", "/api/admin/sports", json={"enabled": ["Падел"]}).status_code == 403

    catalogue = world.admin.ok("GET", "/api/admin/sports")
    assert len(catalogue) > 50
    world.admin.ok("PUT", "/api/admin/sports", json={"enabled": ["ОФП", "Падел"]})
    assert world.client.get("/api/sports").json() == ["ОФП", "Падел"]

    assert world.admin.call("PUT", "/api/admin/sports", json={"enabled": []}).status_code == 422
    assert world.admin.call("PUT", "/api/admin/sports", json={"enabled": ["Несуществующий спорт"]}).status_code == 409
    assert world.client.get("/api/sports").json() == ["ОФП", "Падел"]
