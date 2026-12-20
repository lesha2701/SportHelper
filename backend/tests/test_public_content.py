"""Public HTML and app handoff must share eligibility, without exposing drafts/account data."""
from uuid import uuid4
from xml.etree import ElementTree

import pytest
from app.config import get_settings
from app.api.routes.public_content import post_blocks
from tests.admin_world import Browser, world, pg, live_client, publish_listing, sql  # noqa:F401
from tests.test_blog import publish, article
from tests.test_public_discovery import Document


@pytest.fixture
def content(world):
    coach = Browser(world.client, 'seo-coach@example.com', 'Тренер', 'coach')
    listing = publish_listing(coach, 'Теннис: техника и практика')
    post = publish(world, coach, title='План индивидуальной тренировки', blocks=[
        {'type':'heading','text':'Начните с цели'},
        {'type':'paragraph','text':'**Практический пример**: упражнение, обратная связь и следующий шаг. *От занятия к результату*.'},
        {'type':'list','items':['Разминка','Техника','Практика']},
        {'type':'quote','text':'Сравнивайте себя с собой вчерашним.'},
    ])
    world.client.cookies.clear()
    return world, coach, listing, post


def test_home_is_real_html_with_public_listing_links_brand_and_contest(content):
    world, coach, listing, _ = content
    r = world.client.get('/')
    assert r.status_code == 200
    doc = Document(r.text)
    assert 'Хватит ждать —' in ''.join(doc.h1)
    assert f'/trainers/{coach.user_id}' in doc.links
    assert f'/coaches?listing={listing["id"]}' in doc.links
    assert 'schema.org/Organization' in r.text
    assert 'data-product-demo' in r.text and 'data-home-contest' in r.text
    assert '/app-entry.js' not in r.text  # content does not depend on mounting the app


@pytest.mark.parametrize('path', ['/?match=1','/?book=demo','/?invite=demo','/blog?app=1'])
def test_app_intents_get_an_empty_noindex_shell_without_any_private_data(content, path):
    world, coach, _, post = content
    r = world.client.get(path)
    assert r.status_code == 200
    assert '<div id="root"></div>' in r.text and '/app-entry.js' in r.text
    assert r.headers['cache-control'] == 'no-store'
    assert r.headers['x-robots-tag'] == 'noindex,follow'
    assert coach.email not in r.text and post['title'] not in r.text


def test_session_cookie_selects_app_but_never_authenticates_or_embeds_data(content):
    world, coach, _, _ = content
    name = get_settings().session_cookie_name
    world.client.cookies.set(name, 'not-a-session')
    r = world.client.get('/')
    assert '/app-entry.js' in r.text and coach.email not in r.text
    assert world.client.get('/api/auth/me').status_code == 401
    world.client.cookies.clear()
    assert '/app-entry.js' not in world.client.get('/').text


def test_coach_profile_has_readable_public_fields_and_person_breadcrumb_markup(content):
    world, coach, listing, _ = content
    sql(world.dsn, "UPDATE coach_profiles SET description=$2 WHERE user_id=$1::uuid", coach.user_id, 'Опыт работы. <script>alert(1)</script>')
    sql(world.dsn, "UPDATE coach_applications SET admin_note='PRIVATE_REVIEW_NOTE',qualification='PRIVATE_CERTIFICATE' WHERE user_id=$1::uuid", coach.user_id)
    r = world.client.get('/trainers/' + coach.user_id)
    assert r.status_code == 200
    assert 'schema.org/Person' in r.text and 'schema.org/BreadcrumbList' in r.text
    assert '<script>alert' not in r.text and '&lt;script&gt;' in r.text
    assert 'PRIVATE_REVIEW_NOTE' not in r.text and 'PRIVATE_CERTIFICATE' not in r.text
    assert f'/coaches?listing={listing["id"]}' in Document(r.text).links
    assert 'О тренере' in r.text
    sql(world.dsn, 'UPDATE coach_listings SET moderation_hidden_at=now() WHERE id=$1::uuid', listing['id'])
    assert world.client.get('/trainers/' + coach.user_id).status_code == 404
    assert '/trainers/' + coach.user_id not in world.client.get('/sitemap.xml').text


def test_article_first_response_has_full_body_safe_formatting_dates_and_article_markup(content):
    world, coach, _, post = content
    r = world.client.get('/blog/' + post['id'])
    assert r.status_code == 200
    assert Document(r.text).h1 == [post['title']]
    assert '<strong>Практический пример</strong>' in r.text
    assert '<em>От занятия к результату</em>' in r.text
    assert '<li>Разминка</li>' in r.text and '<blockquote>' in r.text
    assert 'schema.org/Article' in r.text and 'itemprop="headline"' in r.text
    assert 'itemprop="datePublished"' in r.text and 'itemprop="dateModified"' in r.text
    assert f'/trainers/{coach.user_id}' in Document(r.text).links
    assert f'/blog/{post["id"]}?app=1' in Document(r.text).links
    assert '/blog/' + post['id'] in world.client.get('/sitemap.xml').text
    assert '/blog/' + post['id'] in Document(world.client.get('/blog').text).links


@pytest.mark.parametrize('status', ['draft','pending','rejected','removed'])
def test_non_published_articles_never_leak_to_guest_html_or_sitemap(content, status):
    world, _, _, post = content
    sql(world.dsn, 'UPDATE posts SET status=$2 WHERE id=$1::uuid', post['id'], status)
    r = world.client.get('/blog/' + post['id'])
    assert r.status_code == 404 and post['title'] not in r.text
    assert r.headers['x-robots-tag'] == 'noindex,follow'
    assert '/blog/' + post['id'] not in world.client.get('/sitemap.xml').text
    assert '/blog/' + post['id'] not in Document(world.client.get('/blog').text).links


def test_banned_deleted_authors_and_deleted_posts_are_not_public(content):
    world, coach, _, post = content
    sql(world.dsn, "UPDATE users SET is_banned=TRUE WHERE id=$1::uuid", coach.user_id)
    assert world.client.get('/blog/' + post['id']).status_code == 404
    assert post['id'] not in world.client.get('/sitemap.xml').text
    sql(world.dsn, "UPDATE users SET is_banned=FALSE,deleted_at=now() WHERE id=$1::uuid", coach.user_id)
    assert world.client.get('/blog/' + post['id']).status_code == 404
    sql(world.dsn, "UPDATE users SET deleted_at=NULL WHERE id=$1::uuid", coach.user_id)
    sql(world.dsn, "UPDATE posts SET deleted_at=now() WHERE id=$1::uuid", post['id'])
    assert world.client.get('/blog/' + post['id']).status_code == 404


def test_player_author_privacy_setting_is_preserved_in_structured_data(world):
    player = Browser(world.client, 'private-author@example.com', 'Имя', 'player')
    player.ok('PUT','/api/profile/player',json={'full_name':'PRIVATE_FULL_NAME','sport':'Баскетбол','position':None,'birth_date':None,'height_cm':None,'weight_kg':None,'description':None})
    post = publish(world, player)
    world.client.cookies.clear()
    r = world.client.get('/blog/' + post['id'])
    assert r.status_code == 200
    assert 'PRIVATE_FULL_NAME' not in r.text and player.email not in r.text
    assert 'itemprop="name">Имя</span>' in r.text


def test_unknown_public_urls_are_html_404_and_unknown_api_stays_json(world):
    world.client.cookies.clear()
    for path in ['/not-real','/blog/not-real','/blog/' + str(uuid4()),'/trainers/' + str(uuid4()),'/assets/missing.js','/blog?page=999']:
        r = world.client.get(path)
        assert r.status_code == 404, path
        assert r.headers['content-type'].startswith('text/html')
        assert r.headers['x-robots-tag'] == 'noindex,follow'
        assert '<h1>Эта страница не найдена</h1>' in r.text
    r = world.client.get('/api/not-real')
    assert r.status_code == 404 and r.headers['content-type'].startswith('application/json')
    assert world.client.get('/api/health/', follow_redirects=False).status_code == 307
    slash = world.client.get('/login/?next=%2F', follow_redirects=False)
    assert slash.status_code == 308 and slash.headers['location'] == '/login?next=%2F'


def test_inline_and_block_renderer_never_interprets_author_html():
    rendered = post_blocks([{'type':'paragraph','text':'**<img src=x onerror=alert(1)>** & "text"'}, {'type':'list','items':['<script>unsafe</script>']}, {'type':'heading','text':'<h1>fake</h1>'}])
    assert '<img' not in rendered and '<script>' not in rendered and '<h1>' not in rendered
    assert '<strong>&lt;img' in rendered and '<h2>&lt;h1&gt;' in rendered


def test_private_draft_can_only_handoff_to_its_verified_author(content):
    world, coach, _, post = content
    sql(world.dsn, "UPDATE posts SET status='draft',reject_reason='PRIVATE_NOTE' WHERE id=$1::uuid", post['id'])
    own = coach.call('GET', '/blog/' + post['id'])
    assert own.status_code == 200 and '/app-entry.js' in own.text
    assert post['title'] not in own.text and 'PRIVATE_NOTE' not in own.text
    world.client.cookies.clear()
    world.client.cookies.set(get_settings().session_cookie_name, 'fake-session')
    assert world.client.get('/blog/' + post['id']).status_code == 404
