"""Coach editing, legacy clients and public comparison share persisted details."""
from tests.test_public_content import content, world, pg, live_client  # noqa:F401
from tests.admin_world import Browser, sql


DETAILS = {
    'target_audience': 'Новички и любители от 16 лет',
    'training_goals': 'Улучшить бросок <script>bad()</script>',
    'training_locations': 'Москва, Сокол — зал у метро',
    'first_session': 'Знакомство, разминка и оценка техники.\nОбсуждаем дальнейший план.',
}
BASE = {'full_name': 'Тренер', 'sport': 'Баскетбол', 'experience_years': 5}


def test_coach_can_edit_details_and_legacy_updates_preserve_them(content):
    w, coach, listing, _ = content
    result = coach.ok('PUT', '/api/profile/coach', json={**BASE, **DETAILS})
    assert all(result[key] == value for key, value in DETAILS.items())
    me = coach.ok('GET', '/api/profile/me')['coach']
    assert me['first_session'] == DETAILS['first_session']
    public = coach.ok('GET', f'/api/coaches/{coach.user_id}/profile')
    assert public['target_audience'] == DETAILS['target_audience']
    # Old clients sending only the original fields must not erase the new ones.
    legacy = coach.ok('PUT', '/api/profile/coach', json=BASE)
    assert legacy['training_goals'] == DETAILS['training_goals']
    w.client.cookies.clear()
    page = w.client.get('/trainers/' + coach.user_id)
    assert page.status_code == 200
    assert 'Первая тренировка' in page.text and 'Сокол' in page.text
    assert '<script>bad()' not in page.text and '&lt;script&gt;' in page.text
    # Explicitly clearing a field is supported, including whitespace-only values.
    cleared = coach.ok('PUT', '/api/profile/coach', json={**BASE, 'first_session': '  '})
    assert cleared['first_session'] is None
    assert cleared['target_audience'] == DETAILS['target_audience']


def test_profile_details_limits_and_owner_boundary(content):
    w, coach, _, _ = content
    response = coach.call('PUT', '/api/profile/coach', json={**BASE, 'first_session': 'x' * 1501})
    assert response.status_code == 422
    coach.ok('PUT', '/api/profile/coach', json={**BASE, **DETAILS})
    other = Browser(w.client, 'another-details@example.com', 'Другой', 'coach')
    other.ok('PUT', '/api/profile/coach', json={**BASE, 'target_audience': 'Другая аудитория'})
    assert coach.ok('GET', '/api/profile/me')['coach']['target_audience'] == DETAILS['target_audience']


def test_city_summary_uses_unique_coaches_and_only_eligible_city_listings(content):
    w, coach, listing, _ = content
    coach.ok('PUT', '/api/profile/coach', json={**BASE, **DETAILS})
    sql(w.dsn, "UPDATE coach_listings SET location='Москва, Сокол', offers_offline=true, price_per_session=2500, currency='RUB' WHERE id=$1::uuid", listing['id'])
    w.client.cookies.clear()
    page = w.client.get('/coaches/basketball/moscow')
    assert page.status_code == 200
    assert 'От 2 500 ₽' in page.text and 'Тренеров в подборке' in page.text
    assert 'Новички и любители от 16 лет' in page.text
    assert 'Москва, Сокол' in page.text and '<script>bad()' not in page.text
    sql(w.dsn, 'UPDATE coach_listings SET moderation_hidden_at=now() WHERE id=$1::uuid', listing['id'])
    assert w.client.get('/coaches/basketball/moscow').status_code == 404
