"""Public HTML documents. Session cookies select the SPA, never grant access to data."""
from __future__ import annotations

import re
from html import escape
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.exception_handlers import http_exception_handler

from app.api.deps import get_db, get_settings_dep, get_optional_user
from app.config import Settings
from app.api.routes.public_discovery import page, origin, breadcrumbs, listing_card, direction_links, match_cta
from app.repositories import blog as blog_repo, profiles as profiles_repo, coach_reviews as reviews_repo
from app.services import blog as blog_svc, coach_discovery as discovery

router = APIRouter(include_in_schema=False)
APP_INTENTS = {"invite", "open", "book", "coach", "listing", "match", "app"}


def wants_app(request: Request, settings: Settings) -> bool:
    # This returns an empty, noindex shell only. The existing session/auth API
    # remains the authority, including for fake or expired cookies.
    return bool(request.cookies.get(settings.session_cookie_name)) or request.query_params.get("app") == "1"


def app_shell(settings: Settings, path: str) -> HTMLResponse:
    return page(settings, path, "Личный кабинет", "SportArenaGlobal: личный кабинет, тренировки и записи.", "", spa=True)


def not_found(settings: Settings, path: str) -> HTMLResponse:
    return page(settings, path, "Страница не найдена", "Перейдите на главную или найдите тренера в каталоге.",
                '<section class="catalog-hero"><p class="eyebrow">Ошибка 404</p><h1>Эта страница не найдена</h1><p class="lead">Возможно, адрес изменился или страница больше не доступна. Можно вернуться на главную или выбрать тренера.</p><div class="actions"><a class="button" href="/">На главную</a><a class="button ghost" href="/coaches/directions">Найти тренера</a></div></section>', status=404)


def uuid_or_none(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


def inline(text: str) -> str:
    result, last = [], 0
    for match in re.finditer(r"\*\*(.+?)\*\*|\*(.+?)\*", text):
        result.append(escape(text[last:match.start()]))
        tag, value = ("strong", match[1]) if match[1] is not None else ("em", match[2])
        result.append(f"<{tag}>{escape(value)}</{tag}>")
        last = match.end()
    result.append(escape(text[last:]))
    return ''.join(result).replace("\n", "<br>")


def post_blocks(blocks: list[dict]) -> str:
    parts = []
    for block in blog_svc.normalize_blocks(blocks):
        kind = block["type"]
        if kind == "list":
            parts.append('<ul>' + ''.join('<li>' + inline(item) + '</li>' for item in block["items"]) + '</ul>')
        else:
            tag = {"heading": "h2", "quote": "blockquote", "paragraph": "p"}[kind]
            parts.append(f'<{tag}>' + inline(block["text"]) + f'</{tag}>')
    return ''.join(parts)


def article_card(card: dict) -> str:
    cover = f'<img src="/api/files/{card["cover_file_id"]}" alt="" loading="lazy" width="640" height="360">' if card.get("cover_file_id") else ''
    return f'''<article class="article-card">{cover}<div><p class="eyebrow">{escape(card['sport'])}</p><h2><a href="/blog/{card['id']}">{escape(card['title'])}</a></h2><p>{escape(card['excerpt'])}</p><span class="note">{escape(card['author']['name'])}</span><a class="article-read" href="/blog/{card['id']}">Читать статью ↗</a></div></article>'''


def product_preview() -> str:
    days = ''.join(f'<button type="button" data-demo-day="{i}" aria-pressed="{str(i == 1).lower()}"><span>{label}</span><strong>{12+i}</strong></button>' for i, label in enumerate(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]))
    return f'''<section class="home-preview" data-product-demo><p class="eyebrow">Загляните внутрь</p><h2>От первого занятия до прогресса</h2><p class="note">Интерактивный пример · демонстрационные данные</p><div class="actions demo-tabs" role="group" aria-label="Раздел примера"><button type="button" data-demo-tab="calendar" aria-pressed="true">Календарь</button><button type="button" data-demo-tab="plan" aria-pressed="false">План и задания</button><button type="button" data-demo-tab="progress" aria-pressed="false">Прогресс</button></div><div class="demo-panel" data-demo-panel="calendar"><h3>Эта неделя</h3><div class="demo-days">{days}</div><div class="demo-session" data-demo-session><span>18:30 · 60 минут</span><strong>Индивидуальная тренировка</strong><p>Баскетбол · запись подтверждена</p></div></div><div class="demo-panel" data-demo-panel="plan" hidden><h3>План занятия</h3><ol class="demo-exercises"><li>Разминка · 10 минут</li><li>Техника броска · 3 подхода по 10 бросков</li><li>Заминка · 5 минут</li></ol><h3>Домашнее задание</h3><p>Ведение мяча: 3 подхода по 2 минуты.</p><button class="button ghost small" type="button" data-demo-report aria-pressed="false">Попробовать отправить отчёт</button></div><div class="demo-panel" data-demo-panel="progress" hidden><h3>Результаты упражнений, регулярность и время занятий</h3><p>Сравнивайте свои результаты от тренировки к тренировке.</p><div class="demo-chart" role="img" aria-label="Пример: 4, 5, 6 и 7 точных бросков из 10 за четыре недели"><p>Точные броски из 10 · пример</p><div>{''.join(f'<span><b>{v}/10</b><i class="bar-{v}"></i><small>Нед. {i+1}</small></span>' for i,v in enumerate([4,5,6,7]))}</div></div></div></section>'''


async def home_contest(conn) -> str:
    from app.api.routes.contests import current
    contest = await current(preview=True, user=None, conn=conn)
    if not contest:
        return ''
    title, cid = escape(contest['title']), str(contest['id'])
    phases = {"upcoming": "Скоро старт", "active": "Конкурс идёт", "review": "Подводим итоги", "finalized": "Итоги конкурса"}
    phase = phases.get(contest['phase'], "Ежемесячный вызов")
    from urllib.parse import urlsplit
    image_url = contest.get('banner_url') or ''
    try:
        image_parts = urlsplit(image_url)
        valid_image = (image_url.startswith('/') and not image_url.startswith('//') or (image_parts.scheme == 'https' and image_parts.netloc)) and not any(ord(ch) < 33 or ch == chr(92) for ch in image_url)
    except ValueError:
        valid_image = False
    art = f'<img class="winter-tree contest-poster" src="{escape(image_url, quote=True)}" alt="" loading="lazy">' if valid_image else ('<svg class="winter-tree" viewBox="0 0 180 190" aria-hidden="true"><path fill="#ff3038" d="M90 10 140 70H119L156 121H132L169 168H11L48 121H24L61 70H40Z"/><path fill="none" stroke="#fff0c9" stroke-width="3" d="M62 65Q90 82 118 65M45 115Q90 140 135 115M24 161Q90 185 156 161"/><path fill="#fff0c9" d="m90 0 5 10 12 1-9 8 3 12-11-6-11 6 3-12-9-8 12-1Z"/><path fill="#ba9480" d="M85 169h10v20H85Z"/></svg>' if contest['theme'] == 'winter' else '<span class="contest-trophy" aria-hidden="true">☆</span>')
    # Same per-contest preference as the React banner. A new contest starts expanded.
    return f'''<section class="home-contest" data-home-contest="{cid}" aria-label="Конкурс: {title}"><div data-contest-expanded><p class="eyebrow">Ежемесячный вызов · {phase}</p><h2>{title}</h2><p>Тренируйтесь с тренером. Поднимайтесь в рейтинге. Три места — три приза.</p><a class="button" href="/contests/{cid}">Рейтинг и призы ↗</a>{art}</div><a data-contest-compact href="/contests/{cid}" hidden><strong>{title}</strong><span>{phase} · Рейтинг и призы ↗</span></a><button type="button" data-contest-toggle aria-expanded="true">Свернуть</button></section>'''


@router.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def homepage(request: Request, conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    if wants_app(request, settings) or APP_INTENTS.intersection(request.query_params):
        return app_shell(settings, "/")
    rows = await discovery.public_rows(conn, settings.admin_emails_list)
    contest = await home_contest(conn)
    body = contest + '''<section class="home-ambassador"><div><p class="eyebrow">Амбассадор SportArenaGlobal</p><h1>Хватит ждать —<br>тренируйся <em>у лучших</em></h1><blockquote><strong>Сергей Карасёв</strong><span>Игрок ПБК «Зенит»</span></blockquote><p class="lead">Найдите тренера под свою цель. Планируйте занятия и замечайте свой прогресс — от первой тренировки к следующей.</p><div class="actions"><a class="button" href="/coaches">Найти тренера</a><a class="button ghost" href="/register">Создать аккаунт</a></div></div><img src="/sergey-karasev.jpg" alt="Сергей Карасёв — амбассадор SportArenaGlobal" width="1122" height="1402" fetchpriority="high"></section><div class="home-trust"><span>Проверяем заявки новых тренеров</span><span>Каталог открыт без регистрации</span><span>Уведомления о занятиях без рекламы</span></div>'''
    body += product_preview()
    body += '<section><p class="eyebrow">Тренеры на платформе</p><h2>Найдите своего наставника</h2><p class="note">Публичные объявления тренеров: стоимость, формат и запись.</p><div class="listings">' + ''.join(listing_card(row) for row in rows[:3]) + '</div><a class="article-read" href="/coaches">Весь каталог →</a></section>' if rows else match_cta()
    body += '''<section class="home-roles"><article><p class="eyebrow">Спортсменам</p><h2>Путь к вашей цели — с понятным планом</h2><p>Найдите тренера, записывайтесь на занятия, ведите календарь и следите за прогрессом.</p><a class="button" href="/for-athletes">Возможности для спортсменов ↗</a></article><article><p class="eyebrow">Тренерам</p><h2>Ваш опыт нужен спортсменам</h2><p>Объявления, расписание, библиотека упражнений, планы занятий и помощь с подбором клиентов.</p><a class="button ghost" href="/for-coaches">Возможности для тренеров ↗</a></article></section><section><p class="eyebrow">О платформе</p><h2>Ближе к своей спортивной цели</h2><p class="lead">SportArenaGlobal объединяет спортсменов и тренеров для индивидуальных занятий. Мы создаём место, где проще найти специалиста, договориться о тренировке и продолжить работу над результатом.</p></section><section class="faq"><h2>Частые вопросы</h2><details><summary>Как вы проверяете тренеров?</summary><p>Тренер заполняет анкету и прикладывает документы о квалификации. Администраторы проверяют заявку. Проверочные документы остаются приватными.</p></details><details><summary>Нужно ли регистрироваться, чтобы выбрать тренера?</summary><p>Нет. Каталог, объявления и профили можно посмотреть заранее. Аккаунт понадобится для записи на занятие.</p></details><details><summary>Что делать, если я не знаю, кого выбрать?</summary><p>Расскажите о цели, формате и бюджете — команда поможет с подбором.</p><a href="/coaches?match=1">Подобрать тренера →</a></details><details><summary>Где узнать условия оплаты и отмены?</summary><p>Стоимость указана в объявлении, условия оплаты доступны при записи. Подробнее — в <a href="/service-terms">правилах тренировочных услуг</a>.</p></details></section><section><p class="eyebrow">Под ваш вид спорта и город</p><h2>Доступные направления</h2>'''
    body += direction_links(rows) + '</section>' + match_cta()
    return page(settings, "/", "Тренеры и индивидуальные тренировки", "Найдите тренера для индивидуальных занятий: профили, стоимость и запись. Календарь, планы тренировок, упражнения и ваш прогресс в SportArenaGlobal.", body)


@router.api_route("/trainers/{coach_id}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def coach_profile(coach_id: str, conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    path, uid = f"/trainers/{coach_id}", uuid_or_none(coach_id)
    if uid is None:
        return not_found(settings, path)
    rows = await discovery.public_rows(conn, settings.admin_emails_list)
    own = [row for row in rows if row['coach_user_id'] == uid]
    if not own:
        return not_found(settings, path)
    profile = await profiles_repo.get_public_coach_profile(conn, uid)
    reviews = await reviews_repo.list_recent_for_coach(conn, uid, limit=20)
    name, sport = escape(profile['full_name']), escape(profile['sport'])
    description = f"{profile['full_name']} — тренер, {profile['sport']}. Опыт, описание занятий, стоимость и запись на индивидуальные тренировки."
    avatar = f'<img class="coach-avatar" src="/api/files/{profile["avatar_file_id"]}" alt="{name}" width="112" height="112">' if profile.get('avatar_file_id') else f'<span class="coach-avatar initials" aria-hidden="true">{escape(profile["full_name"][:1])}</span>'
    about = escape(profile.get('description') or 'Познакомьтесь с объявлениями тренера: там указаны описание занятий, формат и доступное время.')
    spec = f'<p class="profile-specialization">{escape(profile["specialization"])}</p>' if profile.get('specialization') else ''
    experience = f'<span class="profile-pill">Опыт: {profile["experience_years"]} лет</span>' if profile.get('experience_years') is not None else ''
    details = '<div class="coach-details-grid">' + ''.join(f'<section class="coach-detail"><h2>{label}</h2><p>{escape(profile[key])}</p></section>' for key, label in [("target_audience", "Кому подойдут занятия"), ("training_goals", "С какими целями помогу"), ("training_locations", "Где тренируемся"), ("first_session", "Первая тренировка")] if profile.get(key)) + '</div>'
    body = breadcrumbs(settings, [("Главная", "/"), ("Тренеры", "/coaches/directions"), (profile['full_name'], path)])
    body += f'''<section class="public-profile" itemscope itemtype="https://schema.org/Person"><div class="profile-heading">{avatar}<div><p class="eyebrow">Тренер по индивидуальной подготовке</p><h1 itemprop="name">{name}</h1><span itemprop="knowsAbout">{sport}</span>{spec}<div class="chips">{experience}</div></div></div><div class="profile-about"><h2>О тренере</h2><p itemprop="description">{about}</p></div>{details}<a class="button ghost small" href="/coaches?coach={uid}">Профиль в приложении ↗</a></section><section><h2>Занятия с тренером</h2><p class="note">Откройте объявление, чтобы посмотреть время и отправить заявку.</p><div class="listings">{''.join(listing_card(row) for row in own)}</div></section><section class="public-reviews"><h2>Отзывы спортсменов</h2>'''
    body += ''.join(f'<article><div><strong>{escape(r["athlete_first_name"] or "Спортсмен")}</strong><span>Оценка {int(r["rating"])}/5</span></div><p>{escape(r["text"] or "Без комментария")}</p></article>' for r in reviews) if reviews else '<p class="note">Пока нет отзывов.</p>'
    body += '</section>'
    return page(settings, path, f"{profile['full_name']} — тренер, {profile['sport']}", description, body)


@router.api_route("/blog", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def blog_feed(request: Request, conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    if wants_app(request, settings) or request.query_params.get('view') in ('mine', 'bookmarks'):
        return app_shell(settings, '/blog')
    try:
        number = int(request.query_params.get('page', '1'))
    except ValueError:
        return not_found(settings, '/blog')
    if number < 1 or number > 1000:
        return not_found(settings, '/blog')
    total, cards = await blog_repo.list_feed(conn, viewer=None, sport=None, author_id=None, sort='new', limit=12, offset=(number-1)*12)
    if number > 1 and not cards:
        return not_found(settings, '/blog')
    path = '/blog' + (f'?page={number}' if number > 1 else '')
    heading = 'Статьи о тренировках и спорте' + (f' — страница {number}' if number > 1 else '')
    body = breadcrumbs(settings, [("Главная", "/"), ("Статьи", "/blog")]) + f'<section class="catalog-hero"><p class="eyebrow">Опыт, идеи и практика</p><h1>{heading}</h1><p class="lead">Материалы тренеров и спортсменов о занятиях, развитии и спортивной жизни.</p><a class="button ghost small" href="/blog?app=1">Обсуждения и возможности блога ↗</a></section>'
    body += '<div class="articles-grid">' + ''.join(article_card(card) for card in cards) + '</div>' if cards else '<p class="empty">Здесь появятся первые опубликованные статьи.</p>'
    body += '<nav class="actions pagination" aria-label="Страницы статей">' + (f'<a class="button ghost small" href="/blog?page={number-1}">← Назад</a>' if number > 1 else '') + (f'<a class="button ghost small" href="/blog?page={number+1}">Следующие статьи →</a>' if number*12 < total else '') + '</nav>'
    return page(settings, path, heading, 'Читайте материалы тренеров и спортсменов: индивидуальные занятия, развитие навыков, опыт и спортивные события.', body)


@router.api_route("/blog/{post_id}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def article(post_id: str, request: Request, conn=Depends(get_db), settings: Settings = Depends(get_settings_dep), viewer=Depends(get_optional_user)):
    path = f'/blog/{post_id}'
    pid = uuid_or_none(post_id)
    if post_id == 'new':
        return app_shell(settings, path)
    if pid is None:
        return not_found(settings, path)
    row = await blog_repo.get_post(conn, pid, None)
    if row is None:
        return not_found(settings, path)
    if not row['is_public']:
        return app_shell(settings, path) if viewer and row['post_author_id'] == viewer['id'] else not_found(settings, path)
    if wants_app(request, settings):
        return app_shell(settings, path)
    author = blog_repo.author_row(row)
    author_html = escape(author['name'])
    if author['is_coach'] and author['profile_open']:
        eligible = await discovery.public_rows(conn, settings.admin_emails_list)
        if any(r['coach_user_id'] == author['id'] for r in eligible):
            author_html = f'<a href="/trainers/{author["id"]}">{author_html}</a>'
    dates = ''
    for prop, label, value in [('datePublished', 'Опубликовано', row['published_at']), ('dateModified', 'Обновлено', row['updated_at'])]:
        if value:
            dates += f'<span>{label}: <time itemprop="{prop}" datetime="{escape(value.isoformat(), quote=True)}">{value.astimezone(ZoneInfo('Europe/Moscow')):%d.%m.%Y}</time></span>'
    images = await conn.fetch('SELECT id FROM files WHERE id=ANY($1::uuid[]) AND hidden_at IS NULL AND deleted_at IS NULL', list(row['image_ids'])) if row['image_ids'] else []
    visible_images = {r['id'] for r in images}
    gallery = ''.join(f'<img src="/api/files/{fid}" alt="Иллюстрация к статье: {escape(row["title"], quote=True)}" loading="lazy" width="960" height="540">' for fid in row['image_ids'] if fid in visible_images)
    body = breadcrumbs(settings, [("Главная", "/"), ("Статьи", "/blog"), (row['title'], path)])
    body += f'''<article class="public-article" itemscope itemtype="https://schema.org/Article"><header><p class="eyebrow">{escape(row['sport'])}</p><h1 itemprop="headline">{escape(row['title'])}</h1><div class="article-meta"><span itemprop="author" itemscope itemtype="https://schema.org/Person"><span itemprop="name">{author_html}</span></span>{dates}</div><meta itemprop="mainEntityOfPage" content="{escape(origin(settings)+path, quote=True)}"><div class="article-publisher" itemprop="publisher" itemscope itemtype="https://schema.org/Organization"><span itemprop="name">SportArenaGlobal</span></div></header><div class="article-gallery">{gallery}</div><div class="article-body" itemprop="articleBody">{post_blocks(row['body'])}</div><footer><p class="note">Понравилась статья? Обсудите её с другими участниками платформы.</p><a class="button" href="{path}?app=1">Комментарии и обсуждение ↗</a></footer></article>'''
    return page(settings, path, row['title'], blog_svc.excerpt(blog_svc.plain_text(row['body']), 180), body, og_type='article')


@router.api_route("/blog/authors/{author_id}", methods=["GET", "HEAD"])
async def author_app(author_id: str, conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    uid = uuid_or_none(author_id)
    if uid:
        total, _ = await blog_repo.list_feed(conn, viewer=None, sport=None, author_id=uid, sort='new', limit=1, offset=0)
        if total:
            return app_shell(settings, f'/blog/authors/{uid}')
    return not_found(settings, '/blog/authors/' + author_id)


@router.api_route("/blog/{post_id}/edit", methods=["GET", "HEAD"])
async def article_editor(post_id: str, settings: Settings = Depends(get_settings_dep)):
    return app_shell(settings, f'/blog/{post_id}/edit') if uuid_or_none(post_id) else not_found(settings, f'/blog/{post_id}/edit')


# Let FastAPI keep its normal route matching (including API slash redirects).
# Only its public 404 response is replaced, never an authentication/API error.
async def public_http_error(request: Request, exc, settings: Settings):
    if exc.status_code != 404 or request.url.path == '/api' or request.url.path.startswith('/api/'):
        return await http_exception_handler(request, exc)
    known_spa = {'/login','/register','/forgot-password','/verify-email','/confirm-email-change','/reset-password','/password-changed','/claim','/coaches','/for-coaches','/admin','/payments/return','/contests','/terms','/coach-offer','/service-terms','/privacy','/consent-player','/consent-coach','/consent-coach-dissemination'}
    path = request.url.path
    if path.endswith('/') and path.rstrip('/') in known_spa:
        target = path.rstrip('/') + ('?' + request.url.query if request.url.query else '')
        return RedirectResponse(target, status_code=308)
    return not_found(settings, path)
