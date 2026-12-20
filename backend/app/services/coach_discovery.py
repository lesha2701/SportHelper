"""Indexable public directions. No arbitrary filter combinations or private profile data."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.repositories.coach_listings import PUBLIC_LISTING
from app.repositories.admin_accounts import is_admin_account


@dataclass(frozen=True)
class Sport:
    slug: str
    name: str
    phrase: str
    aliases: tuple[str, ...] = ()


SPORTS = (
    Sport("basketball", "Баскетбол", "по баскетболу"),
    Sport("football", "Футбол", "по футболу"),
    Sport("volleyball", "Волейбол", "по волейболу"),
    Sport("hockey", "Хоккей", "по хоккею"),
    Sport("tennis", "Большой теннис", "по теннису", ("Теннис",)),
    Sport("table-tennis", "Настольный теннис", "по настольному теннису"),
    Sport("swimming", "Плавание", "по плаванию"),
    Sport("boxing", "Бокс", "по боксу"),
    Sport("martial-arts", "Боевые искусства", "по боевым искусствам"),
    Sport("fitness", "Фитнес", "по фитнесу"),
    Sport("athletics", "Лёгкая атлетика", "по лёгкой атлетике"),
    Sport("gymnastics", "Гимнастика", "по гимнастике"),
    Sport("conditioning", "ОФП", "по общей физической подготовке"),
    Sport("handball", "Гандбол", "по гандболу"),
    Sport("futsal", "Футзал", "по футзалу", ("Мини-футбол",)),
    Sport("rugby", "Регби", "по регби"),
    Sport("esports", "Киберспорт", "по киберспорту"),
    Sport("badminton", "Бадминтон", "по бадминтону"),
    Sport("padel", "Падел", "по паделу"),
    Sport("squash", "Сквош", "по сквошу"),
    Sport("beach-volleyball", "Пляжный волейбол", "по пляжному волейболу"),
    Sport("running", "Бег", "по бегу"),
)


@dataclass(frozen=True)
class City:
    slug: str
    name: str
    phrase: str
    aliases: tuple[str, ...] = ()


CITIES = (
    City("moscow", "Москва", "в Москве"),
    City("saint-petersburg", "Санкт-Петербург", "в Санкт-Петербурге", ("СПб", "Санкт Петербург")),
    City("kazan", "Казань", "в Казани"),
    City("ekaterinburg", "Екатеринбург", "в Екатеринбурге"),
    City("novosibirsk", "Новосибирск", "в Новосибирске"),
    City("nizhny-novgorod", "Нижний Новгород", "в Нижнем Новгороде"),
    City("samara", "Самара", "в Самаре"),
    City("krasnodar", "Краснодар", "в Краснодаре"),
    City("sochi", "Сочи", "в Сочи"),
    City("rostov-on-don", "Ростов-на-Дону", "в Ростове-на-Дону"),
    City("ufa", "Уфа", "в Уфе"),
    City("perm", "Пермь", "в Перми"),
    City("chelyabinsk", "Челябинск", "в Челябинске"),
    City("omsk", "Омск", "в Омске"),
    City("krasnoyarsk", "Красноярск", "в Красноярске"),
    City("voronezh", "Воронеж", "в Воронеже"),
    City("volgograd", "Волгоград", "в Волгограде"),
    City("saratov", "Саратов", "в Саратове"),
    City("tyumen", "Тюмень", "в Тюмени"),
    City("tolyatti", "Тольятти", "в Тольятти"),
    City("izhevsk", "Ижевск", "в Ижевске"),
    City("kaliningrad", "Калининград", "в Калининграде"),
    City("vladivostok", "Владивосток", "во Владивостоке"),
    City("khabarovsk", "Хабаровск", "в Хабаровске"),
    City("irkutsk", "Иркутск", "в Иркутске"),
    City("yaroslavl", "Ярославль", "в Ярославле"),
    City("tula", "Тула", "в Туле"),
    City("ryazan", "Рязань", "в Рязани"),
    City("khimki", "Химки", "в Химках"),
    City("mytishchi", "Мытищи", "в Мытищах"),
    City("balashikha", "Балашиха", "в Балашихе"),
    City("podolsk", "Подольск", "в Подольске"),
    City("korolyov", "Королёв", "в Королёве"),
    City("odintsovo", "Одинцово", "в Одинцово"),
)


def normalized(value: str) -> str:
    return " ".join(value.casefold().replace("ё", "е").split())


def sport_matches(row: dict, sport: Sport) -> bool:
    # Compound specialisations can name several sports, but a substring must not
    # turn «настольный теннис» into ordinary tennis or «пляжный волейбол» into volleyball.
    names = {normalized(sport.name), *(normalized(a) for a in sport.aliases)}
    return any(normalized(part) in names for part in re.split(r"[,;/]", row.get("sport") or ""))


def city_matches(row: dict, city: City) -> bool:
    if not row.get("offers_offline"):
        return False
    location = normalized(row.get("location") or "")
    return any(re.search(r"(?<!\w)" + re.escape(normalized(name)) + r"(?!\w)", location)
               for name in (city.name, *city.aliases))


async def public_rows(conn, admin_emails: list[str]) -> list[dict[str, Any]]:
    """One query; never retrieve tax IDs, contacts, applications or documents.

    Use the marketplace's public predicate, with extra eligibility checks for
    indexable pages. Legacy approved coaches have no application row.
    """
    rows = await conn.fetch(
        f"""SELECT cl.id, cl.coach_user_id, cl.title, cl.description, cl.price_per_session, cl.currency,
                   cl.location, cl.offers_online, cl.offers_offline, cl.session_duration_minutes,
                   cp.full_name AS coach_name, cp.sport, cp.experience_years,
                   cp.target_audience, cp.training_goals
            FROM coach_listings cl
            JOIN coach_profiles cp ON cp.user_id = cl.coach_user_id
            JOIN users u ON u.id = cl.coach_user_id
            WHERE {PUBLIC_LISTING} AND u.deleted_at IS NULL
              AND NOT {is_admin_account('u', '$1')}
              AND (cl.offers_online OR cl.offers_offline)
              AND NOT EXISTS (SELECT 1 FROM coach_applications ca
                              WHERE ca.user_id=u.id AND ca.status <> 'approved')
            ORDER BY cl.created_at, cl.id""",
        [email.lower() for email in admin_emails],
    )
    return [dict(row) for row in rows]


def directions(rows: list[dict]) -> list[tuple[Sport, list[dict], list[City]]]:
    result = []
    for sport in SPORTS:
        selected = [row for row in rows if sport_matches(row, sport)]
        if selected:
            result.append((sport, selected, [city for city in CITIES if any(city_matches(row, city) for row in selected)]))
    return result
