"""Server-rendered advertising/catalogue pages, deliberately outside the mobile API."""
from __future__ import annotations

from html import escape
from urllib.parse import urlsplit
from xml.sax.saxutils import escape as xml_escape

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, Response

from app.api.deps import get_db, get_settings_dep
from app.config import Settings
from app.services import coach_discovery as discovery
from app.repositories import blog as blog_repo

router = APIRouter(include_in_schema=False)
MATCH = "/coaches?match=1"


def origin(settings: Settings) -> str:
    parts = urlsplit(settings.app_base_url or "https://sportarenaglobal.ru")
    return f"{parts.scheme}://{parts.netloc}"


def page(settings: Settings, path: str, title: str, description: str, body: str, *, status: int = 200, spa: bool = False, og_type: str = "website") -> HTMLResponse:
    canonical = escape(origin(settings) + path, quote=True)
    robots = "index,follow" if status == 200 and not spa else "noindex,follow"
    if spa:
        content = '<div id="root"></div><script type="module" src="/app-entry.js"></script>'
    else:
        organization_id = escape(origin(settings) + "/#organization", quote=True)
        content = f'''<header class="site-header"><a class="brand" href="/" aria-label="SportArenaGlobal — на главную" itemscope itemtype="https://schema.org/Organization" itemid="{organization_id}"><img itemprop="logo" src="/apple-touch-icon.png" width="40" height="40" alt=""><span itemprop="name">SportArenaGlobal</span><meta itemprop="url" content="{escape(origin(settings), quote=True)}"></a><nav aria-label="Основная навигация"><a href="/blog">Статьи</a><a href="/for-athletes">Спортсменам</a><a href="/for-coaches">Тренерам</a><button type="button" class="theme" aria-label="Переключить тему" hidden>◐</button><a class="button ghost small" href="/login">Войти</a></nav></header>
<main>{body}</main>
<footer class="site-footer"><div><span>© SportArenaGlobal</span><a href="/terms">Пользовательское соглашение</a><a href="/privacy">Политика обработки персональных данных</a></div><p>ИП Перекрестов Вячеслав Дмитриевич · ИНН: 770373336381 · ОГРН: 326774600747726</p><p>Для связи по вопросам рекламы: <a href="mailto:perekrestov_bus@mail.ru">perekrestov_bus@mail.ru</a></p></footer>'''
    return HTMLResponse(f'''<!doctype html><html lang="ru"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} — SportArenaGlobal</title>
<meta name="description" content="{escape(description, quote=True)}"><meta name="robots" content="{robots}">
<link rel="canonical" href="{canonical}"><meta property="og:type" content="{og_type}">
<meta property="og:title" content="{escape(title, quote=True)} — SportArenaGlobal">
<meta property="og:description" content="{escape(description, quote=True)}"><meta property="og:url" content="{canonical}">
<link rel="icon" href="/favicon-32.png"><meta name="theme-color" content="#121214">
<script src="/theme-init.js"></script><link rel="stylesheet" href="/discovery.css">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800&amp;family=Oswald:wght@500;600;700&amp;display=swap" rel="stylesheet">
<script src="/discovery.js" defer></script></head><body>{content}</body></html>''', status_code=status, headers={"Cache-Control": "no-store" if spa else "no-cache", "Vary": "Cookie", "X-Robots-Tag": robots})


def breadcrumbs(settings: Settings, items: list[tuple[str, str]]) -> str:
    parts = []
    for position, (label, path) in enumerate(items, 1):
        href = escape(origin(settings) + path, quote=True)
        parts.append(f'<li itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><a itemprop="item" href="{href}"><span itemprop="name">{escape(label)}</span></a><meta itemprop="position" content="{position}"></li>')
    return '<nav aria-label="Хлебные крошки"><ol class="breadcrumbs schema-crumbs" itemscope itemtype="https://schema.org/BreadcrumbList">' + ''.join(parts) + '</ol></nav>'


def match_cta() -> str:
    return f'''<section class="match-cta"><div><p class="eyebrow">Не знаете, кого выбрать?</p><h2>Расскажите о цели.<br>Поможем найти тренера.</h2><p>Учитываем вид спорта, формат, город и бюджет. Предложим подходящих специалистов из тех, кто участвует в подборе. Выбор остаётся за вами.</p></div><a class="button" href="{MATCH}">Подобрать мне тренера <span aria-hidden="true">↗</span></a></section>'''


def direction_links(rows: list[dict]) -> str:
    groups = []
    for sport, selected, cities in discovery.directions(rows):
        city_links = "".join(f'<a href="/coaches/{sport.slug}/{city.slug}">{city.name}</a>' for city in cities)
        listing_count = len({str(row["id"]) for row in selected})
        groups.append(f'''<article class="direction"><a class="direction-title" href="/coaches/{sport.slug}">{sport.name} <span aria-hidden="true">↗</span></a><p>Опубликованных объявлений: {listing_count}</p><div class="chips">{city_links or '<span>Смотрите доступные форматы занятий</span>'}</div></article>''')
    return '<div class="directions">' + "".join(groups) + '</div>' if groups else '<p class="empty">Направления появятся здесь, когда тренеры опубликуют объявления. Пока можно оставить запрос на подбор.</p>'


@router.api_route("/for-athletes", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def for_athletes(settings: Settings = Depends(get_settings_dep)):
    body = f'''<nav class="breadcrumbs" aria-label="Навигация по странице"><a href="#benefits">Возможности</a><a href="#selection">Подбор тренера</a><a href="/coaches/directions">Виды спорта и города</a><a href="#faq">Вопросы</a></nav>
<section class="athlete-hero"><div><p class="eyebrow">SportArenaGlobal / Спортсменам</p><h1>Ваша цель.<br><em>Ваш тренер.<br>Ваш прогресс.</em></h1><p class="lead">Вернуться в спорт, освоить технику или выйти на новый уровень — начните с наставника, который поможет двигаться к вашей цели.</p><div class="actions"><a class="button" href="{MATCH}">Подобрать мне тренера ↗</a><a class="button ghost" href="/coaches">Посмотреть тренеров</a></div><p class="note">Каталог открыт без регистрации. Для отправки заявки понадобится аккаунт.</p></div>
<div class="progress-demo"><p class="eyebrow">От занятия к результату</p><div class="demo-caption">Пример возможностей · демонстрационные данные</div><h2>Ваш путь становится видимым</h2><div class="demo-session"><span>План занятия</span><strong>Техника → практика → разбор</strong><p>Понятно, над чем работаете и что делать дальше</p></div><div class="demo-chart" role="img" aria-label="Пример прогресса: 4, 5, 6 и 7 точных бросков из 10 за четыре недели"><p>Точные броски из 10 · пример</p><div><span><b>4/10</b><i class="bar-4"></i><small>Нед. 1</small></span><span><b>5/10</b><i class="bar-5"></i><small>Нед. 2</small></span><span><b>6/10</b><i class="bar-6"></i><small>Нед. 3</small></span><span><b>7/10</b><i class="bar-7"></i><small>Нед. 4</small></span></div></div></div></section>
<section id="benefits"><p class="eyebrow">Больше, чем запись на занятие</p><h2>Тренируйтесь с пониманием,<br>куда вы движетесь.</h2><div class="benefits"><article><span class="number">01</span><h3>Найдите своего тренера</h3><p>Сравните специализацию, опыт, стоимость и формат. Или доверьте поиск подходящих вариантов нашей команде.</p></article><article><span class="number">02</span><h3>Держите план перед глазами</h3><p>Смотрите план занятия и рекомендации тренера. Знайте, что отрабатывать между встречами.</p></article><article><span class="number">03</span><h3>Замечайте свои результаты</h3><p>Записывайте результаты упражнений, следите за регулярностью и статистикой. Сравнивайте себя с собой вчерашним.</p></article><article><span class="number">04</span><h3>Не теряйте важное</h3><p>Календарь хранит записи. Подключаемые уведомления помогают помнить о занятиях и изменениях — без рекламных рассылок.</p></article></div></section>
<section id="selection" class="selection"><div><p class="eyebrow">Есть цель, но нет тренера?</p><h2>Мы поможем<br>найти друг друга.</h2><p>Не нужно разбираться во всём самостоятельно. Расскажите, что хотите улучшить и когда вам удобно заниматься.</p><a class="button" href="{MATCH}">Заполнить запрос на подбор ↗</a></div><ol class="steps"><li><span>01</span><div><h3>Расскажите о себе</h3><p>Вид спорта, цель, уровень, город, бюджет и удобное время.</p></div></li><li><span>02</span><div><h3>Посмотрите предложения</h3><p>Команда подберёт варианты среди участвующих в подборе тренеров.</p></div></li><li><span>03</span><div><h3>Выберите своего наставника</h3><p>Познакомьтесь с профилем, выберите тренера и запишитесь на занятие. Стоимость и условия доступны до оплаты.</p></div></li></ol></section>
<section class="browse"><p class="eyebrow">Предпочитаете выбрать сами?</p><h2>Ваш вид спорта. Ваш город.</h2><p>Откройте направления, в которых уже есть опубликованные объявления. Посмотрите подходящих тренеров и доступные форматы.</p><a class="button ghost" href="/coaches/directions">Выбрать вид спорта и город ↗</a></section>
<section id="faq"><p class="eyebrow">Перед первой тренировкой</p><h2>Частые вопросы</h2><div class="faq"><details><summary>Я новичок. Мне подойдёт платформа?</summary><p>Да. Укажите свой уровень и цель в запросе на подбор либо ознакомьтесь с описанием занятий в каталоге. Условия и формат конкретного занятия можно уточнить у тренера.</p></details><details><summary>Нужно ли сразу покупать занятия?</summary><p>Каталог и профили можно посмотреть без регистрации и оплаты. Стоимость занятия указана в объявлении; условия оплаты будут показаны при оформлении записи.</p></details><details><summary>Тренеры проходят проверку?</summary><p>Новые тренеры заполняют анкету и прикладывают документы о квалификации. Администраторы проверяют заявку перед одобрением. Документы для проверки не публикуются в профиле.</p></details><details><summary>Что можно отслеживать в статистике?</summary><p>Результаты упражнений, тренировочное время и регулярность. История и планы занятий помогают видеть, над чем вы работали вместе с тренером.</p></details><details><summary>Что делать, если нужно отменить занятие?</summary><p>Откройте запись в личном кабинете. Возможность отмены, переноса и возврата зависит от времени до занятия и других условий. Перед записью прочитайте <a href="/service-terms">правила тренировочных услуг</a>.</p></details></div></section>
<section class="final-cta"><p class="eyebrow">Следующий шаг — ваш</p><h2>Начните с цели.<br><em>Остальное — шаг за шагом.</em></h2><p>Создайте аккаунт спортсмена, чтобы записываться на занятия и сохранять свою историю тренировок.</p><a class="button" href="/register?role=player">Создать аккаунт спортсмена ↗</a></section>'''
    return page(settings, "/for-athletes", "Спортсменам — найти тренера и отслеживать прогресс",
                "Найдите тренера под свою цель или получите помощь с подбором. Записи на занятия, планы тренировок, результаты упражнений и статистика в SportArenaGlobal.", body)


@router.api_route("/coaches/directions", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def coach_directions(conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    rows = await discovery.public_rows(conn, settings.admin_emails_list)
    return page(settings, "/coaches/directions", "Найти тренера по виду спорта и городу",
                "Выберите вид спорта и город с опубликованными объявлениями тренеров. Сравнивайте занятия и записывайтесь на индивидуальные тренировки.",
                '<nav class="breadcrumbs"><a href="/for-athletes">Спортсменам</a><a href="/coaches">Весь каталог</a></nav><section class="catalog-hero"><p class="eyebrow">От вашей цели — к вашему тренеру</p><h1>Выберите спорт.<br><em>Найдите своего тренера.</em></h1><p class="lead">Здесь только направления, в которых есть опубликованные объявления. Выберите город или посмотрите все предложения по вашему виду спорта.</p></section>' + direction_links(rows) + match_cta())


def listing_card(row: dict) -> str:
    name = escape(row.get("coach_name") or "Тренер")
    coach_link = f'<a href="/trainers/{row["coach_user_id"]}">{name}</a>'
    title = escape(row["title"])
    description = escape((row.get("description") or "Узнайте подробнее о занятии в объявлении.")[:360])
    price = row.get("price_per_session")
    price_text = (f'{price:,.2f}'.rstrip('0').rstrip('.').replace(',', ' ').replace('.', ',') + ' ' + escape('₽' if row.get('currency') == 'RUB' else (row.get('currency') or 'RUB'))) if price is not None else 'Цена по запросу'
    location = escape(row.get("location") or ("Онлайн" if row.get("offers_online") else "Место уточняется"))
    details = ''.join(f'<div class="listing-detail"><span>{label}</span><p>{escape((row.get(key) or "")[:220])}</p></div>' for key, label in [("target_audience", "Кому подойдёт"), ("training_goals", "Цели занятий")] if row.get(key))
    formats = " · ".join(label for key, label in (("offers_offline", "Очно"), ("offers_online", "Онлайн")) if row.get(key))
    duration = f' · {int(row["session_duration_minutes"])} мин' if row.get("session_duration_minutes") else ""
    return f'''<article class="listing"><span class="listing-sport">{escape(row.get("sport") or "")}</span><h2>{title}</h2><p class="coach-name">{coach_link}</p><p class="listing-description">{description}</p>{details}<p class="listing-meta">{location}<br>{formats}{duration}</p><div class="listing-bottom"><strong>{price_text}<small>за занятие</small></strong><a class="button ghost small" href="/coaches?listing={escape(str(row['id']), quote=True)}">Подробнее и запись ↗</a></div></article>'''


def catalogue_overview(selected: list[dict], sport, city) -> tuple[str, str]:
    coach_count = len({str(row["coach_user_id"]) for row in selected})
    prices = [row["price_per_session"] for row in selected if row.get("price_per_session") is not None and row.get("currency") == "RUB"]
    price = ("От " + f"{min(prices):,.2f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",") + " ₽") if prices else "По объявлению"
    formats = " / ".join(label for key, label in [("offers_offline", "Очно"), ("offers_online", "Онлайн")] if any(row.get(key) for row in selected))
    location = city.phrase if city else "по всем городам"
    places = list(dict.fromkeys(row["location"].strip() for row in selected if row.get("offers_offline") and row.get("location", "").strip()))
    places_html = ('<section class="catalogue-places"><h2>Где проходят занятия</h2><p class="note">Места из опубликованных объявлений. Точный зал и условия уточните перед записью.</p><div class="chips">' + ''.join('<span class="profile-pill">' + escape(place) + '</span>' for place in places[:6]) + '</div></section>') if places else ''
    return f'''<section class="catalogue-overview" aria-label="Коротко о занятиях"><div><strong>{coach_count}</strong><span>Тренеров в подборке</span></div><div><strong>{price}</strong><span>За занятие · цены в объявлениях</span></div><div><strong>{formats}</strong><span>Доступные форматы</span></div></section>''', f'''<section class="catalogue-guide"><p class="eyebrow">Выберите под свою цель</p><h2>Ваш тренер — тот, с кем понятен следующий шаг</h2><p>Занятия {escape(sport.phrase)} {escape(location)}: посмотрите, с каким уровнем работает специалист, какие навыки помогает развивать и как проходит первая встреча.</p><div class="catalogue-guide-grid"><article><span>01</span><h3>Сопоставьте цели</h3><p>Откройте профиль: тренер рассказывает, кому подойдут занятия и с чем поможет.</p></article><article><span>02</span><h3>Выберите удобный вариант</h3><p>Сравните место, формат, длительность и стоимость конкретных занятий.</p></article><article><span>03</span><h3>Запишитесь на встречу</h3><p>Посмотрите доступное время в объявлении и отправьте заявку тренеру.</p></article></div></section>{places_html}'''


async def catalogue(sport_slug: str, city_slug: str | None, conn, settings: Settings):
    rows = await discovery.public_rows(conn, settings.admin_emails_list)
    sport = next((s for s in discovery.SPORTS if s.slug == sport_slug), None)
    city = next((c for c in discovery.CITIES if c.slug == city_slug), None) if city_slug else None
    selected = [row for row in rows if sport and discovery.sport_matches(row, sport) and (not city_slug or (city and discovery.city_matches(row, city)))]
    path = f"/coaches/{sport_slug}" + (f"/{city_slug}" if city_slug else "")
    if not selected:
        return page(settings, path, "Направление пока недоступно", "Посмотрите действующие направления или оставьте запрос на подбор тренера.",
                    '<section class="catalog-hero"><p class="eyebrow">Пока нет опубликованных объявлений</p><h1>Здесь пока нет занятий</h1><p class="lead">Выберите другое направление или расскажите нам о своей цели — поможем с подбором.</p><a class="button ghost" href="/coaches/directions">Доступные направления</a></section>' + match_cta(), status=404)
    heading = f"Тренеры {sport.phrase}" + (f" {city.phrase}" if city else "")
    description = f"{heading}: опубликованные объявления, стоимость и форматы индивидуальных занятий. Посмотрите предложения и запишитесь на тренировку или получите помощь с подбором."
    cities = [c for c in discovery.CITIES if any(discovery.city_matches(row, c) for row in rows if discovery.sport_matches(row, sport))]
    links = f'<a href="/coaches/{sport.slug}">Все города</a>' + ''.join(f'<a href="/coaches/{sport.slug}/{c.slug}"' + (' aria-current="page"' if city and c.slug == city.slug else '') + f'>{c.name}</a>' for c in cities)
    overview, guide = catalogue_overview(selected, sport, city)
    body = f'''<nav class="breadcrumbs" aria-label="Хлебные крошки"><a href="/">Главная</a><a href="/coaches/directions">Виды спорта</a><a href="/coaches/{sport.slug}">{sport.name}</a>{f'<span>{city.name}</span>' if city else ''}</nav><section class="catalog-hero"><p class="eyebrow">Индивидуальные занятия / {sport.name}</p><h1>{heading}</h1><p class="lead">Выберите тренера под свою цель: сравните специализацию, описание занятий, стоимость и формат. Откройте объявление, чтобы посмотреть доступное время и отправить заявку.</p><div class="chips" aria-label="Город занятий">{links}</div></section>{overview}<section aria-label="Подходящие объявления"><p class="note">Опубликованных объявлений: {len(selected)}. Стоимость указана за одно занятие.</p><div class="listings">{''.join(listing_card(row) for row in selected)}</div></section>{guide}{match_cta()}<section class="faq"><h2>Перед записью</h2><details><summary>Как выбрать тренера {sport.phrase}{f' {city.phrase}' if city else ''}?</summary><p>Сравните специализацию, опыт и стоимость. В объявлении посмотрите формат занятий и доступное время. Если сомневаетесь, оставьте запрос на подбор — команда предложит подходящие варианты.</p></details><details><summary>Можно ли сначала посмотреть профиль без регистрации?</summary><p>Да. Объявления и профили открыты для просмотра. Аккаунт понадобится для отправки заявки на занятие.</p></details><details><summary>Где узнать условия оплаты и отмены?</summary><p>Стоимость указана в объявлении, условия оплаты доступны при записи. Подробнее — в <a href="/service-terms">правилах тренировочных услуг</a>.</p></details></section>'''
    return page(settings, path, heading + " — цены и запись", description, body)


@router.api_route("/coaches/{sport_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def sport_catalogue(sport_slug: str, conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    return await catalogue(sport_slug, None, conn, settings)


@router.api_route("/coaches/{sport_slug}/{city_slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def city_catalogue(sport_slug: str, city_slug: str, conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    return await catalogue(sport_slug, city_slug, conn, settings)


@router.api_route("/sitemap.xml", methods=["GET", "HEAD"])
async def sitemap(conn=Depends(get_db), settings: Settings = Depends(get_settings_dep)):
    rows = await discovery.public_rows(conn, settings.admin_emails_list)
    paths = ["/", "/coaches", "/blog", "/for-coaches", "/for-athletes", "/coaches/directions"]
    for sport, _, cities in discovery.directions(rows):
        paths.append(f"/coaches/{sport.slug}")
        paths.extend(f"/coaches/{sport.slug}/{city.slug}" for city in cities)
    paths.extend(f'/trainers/{uid}' for uid in sorted({str(row["coach_user_id"]) for row in rows}))
    posts = await blog_repo.public_sitemap_posts(conn)
    paths.extend(f'/blog/{post["id"]}' for post in posts)
    base = origin(settings)
    xml = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{xml_escape(base + path)}</loc></url>' for path in paths) + '</urlset>'
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "no-cache"})
