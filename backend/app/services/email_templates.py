"""Texts of the transactional emails (Russian). Each function returns an
OutgoingEmail; links are built from APP_BASE_URL."""
from __future__ import annotations

from html import escape
from urllib.parse import quote

from app.config import Settings
from app.services.email import OutgoingEmail

_BRAND = "SportArenaGlobal"


def _link(settings: Settings, path: str, token: str, next_path: str | None = None) -> str:
    url = f"{settings.app_base_url.rstrip('/')}{path}?token={quote(token, safe='')}"
    return f"{url}&next={quote(next_path, safe='')}" if next_path else url


def _wrap_html(title: str, paragraphs: list[str], button: tuple[str, str] | None, footer: str) -> str:
    body = "".join(f'<p style="margin:0 0 14px;line-height:1.5">{escape(p)}</p>' for p in paragraphs)
    cta = ""
    if button:
        label, url = button
        cta = (
            f'<p style="margin:22px 0"><a href="{escape(url)}" style="background:#d91e2b;color:#fff;'
            f'text-decoration:none;padding:12px 22px;border-radius:8px;font-weight:700;display:inline-block">'
            f"{escape(label)}</a></p>"
            f'<p style="margin:0 0 14px;color:#5c5e66;font-size:13px">Если кнопка не работает, откройте ссылку: '
            f'<br><span style="word-break:break-all">{escape(url)}</span></p>'
        )
    return (
        '<div style="font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#17181b;max-width:520px;'
        'margin:0 auto;padding:24px">'
        f'<p style="font-size:20px;font-weight:800;margin:0 0 18px;letter-spacing:.02em">{escape(_BRAND)}</p>'
        f'<h1 style="font-size:20px;margin:0 0 14px">{escape(title)}</h1>{body}{cta}'
        f'<p style="margin:26px 0 0;color:#96979e;font-size:12px">{escape(footer)}</p></div>'
    )


def verification_email(
    settings: Settings, to: str, first_name: str, token: str, next_path: str | None = None,
    registration_code: str | None = None,
) -> OutgoingEmail:
    url = _link(settings, "/verify-email", token, next_path)
    hours = settings.email_verify_ttl_hours
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        (f"Код подтверждения: {registration_code}. Введите его на странице регистрации, которую вы оставили открытой."
         if registration_code else "Чтобы завершить регистрацию, подтвердите адрес электронной почты: на странице по ссылке нужно ввести пароль, "
         "который вы указали при регистрации (если не помните — можно задать новый)."),
        ("Код действует 15 минут и используется один раз." if registration_code else f"Ссылка действует {hours} ч. и открывается один раз."),
    ]
    text = "\n\n".join(paragraphs) + f"\n\n{('Если страница закрылась, откройте ссылку и введите выбранный при регистрации пароль: ' if registration_code else 'Подтвердить email: ')}{url}\n\nЕсли вы не регистрировались — просто проигнорируйте письмо: без вашего подтверждения аккаунт не заработает."
    return OutgoingEmail(
        to=to,
        subject=f"Подтвердите email — {_BRAND}",
        text=text,
        html=_wrap_html("Подтвердите email", paragraphs, ("Подтвердить email", url),
                        "Если вы не регистрировались, просто проигнорируйте это письмо."),
    )


def password_reset_email(settings: Settings, to: str, first_name: str, token: str) -> OutgoingEmail:
    url = _link(settings, "/reset-password", token)
    minutes = settings.password_reset_ttl_minutes
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        "Мы получили запрос на восстановление пароля.",
        f"Ссылка действует {minutes} минут и открывается один раз. После смены пароля все активные сессии будут завершены.",
    ]
    text = "\n\n".join(paragraphs) + f"\n\nЗадать новый пароль: {url}\n\nЕсли это были не вы — ничего делать не нужно, пароль останется прежним."
    return OutgoingEmail(
        to=to,
        subject=f"Восстановление пароля — {_BRAND}",
        text=text,
        html=_wrap_html("Восстановление пароля", paragraphs, ("Задать новый пароль", url),
                        "Если это были не вы, ничего делать не нужно — пароль останется прежним."),
    )


def password_changed_email(settings: Settings, to: str, first_name: str) -> OutgoingEmail:
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        "Пароль от вашего аккаунта был изменён.",
        "Если это сделали не вы, срочно восстановите доступ через «Забыли пароль?» и напишите в поддержку.",
    ]
    login = f"{settings.app_base_url.rstrip('/')}/forgot-password"
    return OutgoingEmail(
        to=to,
        subject=f"Пароль изменён — {_BRAND}",
        text="\n\n".join(paragraphs) + f"\n\nВосстановить доступ: {login}",
        html=_wrap_html("Пароль изменён", paragraphs, ("Восстановить доступ", login), "Это автоматическое уведомление безопасности."),
    )


def email_change_confirm_email(settings: Settings, to: str, first_name: str, token: str) -> OutgoingEmail:
    url = _link(settings, "/confirm-email-change", token)
    hours = settings.email_change_ttl_hours
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        "Вы запросили смену адреса электронной почты. Подтвердите новый адрес.",
        f"Ссылка действует {hours} ч. и открывается один раз.",
    ]
    return OutgoingEmail(
        to=to,
        subject=f"Подтвердите новый email — {_BRAND}",
        text="\n\n".join(paragraphs) + f"\n\nПодтвердить: {url}",
        html=_wrap_html("Подтвердите новый email", paragraphs, ("Подтвердить новый адрес", url),
                        "Если вы не запрашивали смену, проигнорируйте письмо."),
    )


def email_change_notice_email(settings: Settings, to: str, first_name: str, new_email: str) -> OutgoingEmail:
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        f"Для вашего аккаунта запрошена смена email на {new_email}.",
        "Если это были не вы, срочно смените пароль в настройках аккаунта.",
    ]
    return OutgoingEmail(
        to=to,
        subject=f"Запрошена смена email — {_BRAND}",
        text="\n\n".join(paragraphs),
        html=_wrap_html("Запрошена смена email", paragraphs, None, "Это автоматическое уведомление безопасности."),
    )


def email_changed_notice_email(settings: Settings, to: str, first_name: str, new_email: str) -> OutgoingEmail:
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        f"Адрес электронной почты вашего аккаунта изменён на {new_email}.",
        "Если это были не вы, немедленно свяжитесь с поддержкой.",
    ]
    return OutgoingEmail(
        to=to,
        subject=f"Email аккаунта изменён — {_BRAND}",
        text="\n\n".join(paragraphs),
        html=_wrap_html("Email аккаунта изменён", paragraphs, None, "Это автоматическое уведомление безопасности."),
    )


def deletion_requested_email(settings: Settings, to: str, first_name: str) -> OutgoingEmail:
    days = settings.account_deletion_grace_days
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        f"Мы получили запрос на удаление аккаунта. Он будет удалён через {days} дн.: личные данные будут обезличены, "
        "а записи, которые нужно хранить по закону (например, финансовая история), сохранятся без привязки к вам.",
        "Передумали? Войдите в аккаунт и отмените удаление в настройках безопасности.",
    ]
    return OutgoingEmail(
        to=to,
        subject=f"Запрос на удаление аккаунта — {_BRAND}",
        text="\n\n".join(paragraphs),
        html=_wrap_html("Запрос на удаление аккаунта", paragraphs, None, "Это автоматическое уведомление безопасности."),
    )


def withdrawal_requested_email(settings: Settings, to: str, first_name: str, amount_text: str) -> OutgoingEmail:
    """A security notice to the account owner: someone (hopefully they) asked to withdraw money. No payout details in it."""
    paragraphs = [
        f"Здравствуйте, {first_name}!",
        f"В вашем аккаунте создана заявка на вывод {amount_text}. Сумма зарезервирована до решения по заявке.",
        "Если это были не вы — срочно смените пароль в настройках аккаунта и напишите в поддержку: заявку можно отменить, пока она не передана на выплату.",
    ]
    return OutgoingEmail(
        to=to,
        subject=f"Заявка на вывод средств — {_BRAND}",
        text="\n\n".join(paragraphs),
        html=_wrap_html("Заявка на вывод средств", paragraphs, None, "Это автоматическое уведомление безопасности."),
    )


def money_notification_email(settings: Settings, to: str, first_name: str, title: str, body: str) -> OutgoingEmail:
    """A copy of an in-app money notification (a payment, an earning, a payout) for people who are not on the site right now.
    The text is the notification's own text, which never carries payment details."""
    paragraphs = [f"Здравствуйте, {first_name}!", body]
    base = (settings.app_base_url or "").rstrip("/")
    button = ("Открыть на сайте", base) if base else None
    return OutgoingEmail(
        to=to,
        subject=f"{title} — {_BRAND}",
        text="\n\n".join(paragraphs + ([base] if base else [])),
        html=_wrap_html(title, paragraphs, button, "Это автоматическое уведомление. Все уведомления также доступны на сайте в колокольчике."),
    )


def support_answer_email(settings: Settings, to: str, first_name: str, subject: str, answer: str) -> OutgoingEmail:
    """The administrators' message in a support request (an answer, or the next one of the conversation). It is also shown on the site, in «Профиль» → «Поддержка»."""
    paragraphs = [f"Здравствуйте, {first_name}!" if first_name else "Здравствуйте!", f"Мы ответили на ваше обращение «{subject}»:", answer]
    base = (settings.app_base_url or "").rstrip("/")
    button = ("Открыть на сайте", base) if base else None
    return OutgoingEmail(
        to=to,
        subject=f"Ответ поддержки — {_BRAND}",
        text="\n\n".join(paragraphs + ([base] if base else [])),
        html=_wrap_html("Ответ поддержки", paragraphs, button, "Чтобы ответить, откройте Профиль → Поддержка: переписка продолжится в этом же обращении."),
    )
