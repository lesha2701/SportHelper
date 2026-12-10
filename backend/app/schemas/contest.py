from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl, field_validator

RULES_VERSION = "2026-12-v1"


class PrizeIn(BaseModel):
    place: int = Field(ge=1, le=3)
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)


class ContestIn(BaseModel):
    month: date
    title: str = Field(min_length=1, max_length=120)
    theme: Literal["winter", "energy", "classic"] = "energy"
    banner_url: HttpUrl | None = None
    prizes: list[PrizeIn] = Field(min_length=3, max_length=3)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value):
        if not value.strip():
            raise ValueError("Укажите название")
        return value.strip()

    @field_validator("banner_url")
    @classmethod
    def https_only(cls, value):
        if value and (
            value.scheme != "https"
            or value.username
            or value.password
            or len(str(value)) > 1000
        ):
            raise ValueError("Нужна HTTPS-ссылка без логина и пароля, до 1000 символов")
        return value

    @field_validator("prizes")
    @classmethod
    def three_places(cls, value):
        if {p.place for p in value} != {1, 2, 3} or any(
            not p.title.strip() for p in value
        ):
            raise ValueError("Заполните три разных призовых места")
        return value


class JoinIn(BaseModel):
    rules_version: Literal["2026-12-v1"]
    accepted: Literal[True]


class ReasonIn(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)

    @field_validator("body")
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError("Напишите сообщение")
        return value.strip()


class DeliveryIn(BaseModel):
    public_note: str = Field(default="", max_length=1000)
