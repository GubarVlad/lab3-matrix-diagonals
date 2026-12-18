from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import (
    AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StrictBool,
    StrictInt, StringConstraints, model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(max_length=5000)]
Role = Literal["USER", "OPERATOR", "ADMIN"]
PodcastStatus = Literal["ONGOING", "FINISHED", "HIDDEN"]
EpisodeStatus = Literal["DRAFT", "PUBLISHED"]
Number = Annotated[StrictInt, Field(gt=0, le=2147483647)]
Duration = Annotated[StrictInt, Field(ge=1, le=86400)]


def check_password(value: str) -> str:
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("Пароль должен содержать букву и цифру")
    return value


def check_audio(value: str) -> str:
    if not value.startswith(("http://", "https://")) or not urlsplit(value).hostname:
        raise ValueError("Укажите URL аудиофайла с протоколом HTTP или HTTPS")
    if any(c.isspace() for c in value):
        raise ValueError("Ссылка на аудиофайл не должна содержать пробелов")
    return value


Password = Annotated[str, StringConstraints(min_length=8, max_length=128), AfterValidator(check_password)]
Audio = Annotated[str, StringConstraints(max_length=1000), AfterValidator(check_audio)]


def normalize_email(value: str) -> str:
    if len(value) > 320:
        raise ValueError("Длина email превышает 320 символов")
    return value.lower()


Email = Annotated[EmailStr, AfterValidator(normalize_email)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class EmailBody(Body):
    email: Email = Field(description="Адрес электронной почты")


class LoginBody(EmailBody):
    password: str = Field(min_length=1, max_length=128, description="Пароль учётной записи")


class CreateAccount(EmailBody):
    password: Password = Field(description="8–128 символов, минимум одна буква и одна цифра")
    fullName: Text = Field(description="Полное имя")


class ResetPassword(EmailBody):
    newPassword: Password = Field(description="Новый пароль из 8–128 символов с буквой и цифрой")


class PodcastCreate(Body):
    title: Text = Field(description="Название подкаста")
    description: Description | None = Field(None, description="Описание подкаста")
    host: Text = Field(description="Имя ведущего")
    category: Category = Field(description="Название категории")
    status: PodcastStatus = Field("ONGOING", description="Статус подкаста")


class EpisodeCreate(Body):
    number: Number = Field(description="Уникальный номер выпуска в пределах подкаста")
    title: Text = Field(description="Название выпуска")
    description: Description | None = Field(None, description="Описание выпуска")
    durationSeconds: Duration = Field(description="Длительность в секундах")
    audioUrl: Audio = Field(description="HTTP(S)-ссылка на аудиофайл")
    status: EpisodeStatus = Field("DRAFT", description="Статус выпуска")


class Patch(Body):
    @model_validator(mode="before")
    @classmethod
    def validate_patch(cls, values):
        if isinstance(values, dict):
            if not values:
                raise ValueError("Передайте хотя бы одно поле")
            for name, value in values.items():
                if value is None and name != "description":
                    raise ValueError(f"Поле {name} не допускает null")
        return values


class PodcastPatch(Patch):
    title: Text = Field(default=None, description="Новое название подкаста")
    description: Description | None = Field(None, description="Описание, null очищает значение")
    host: Text = Field(default=None, description="Имя ведущего")
    category: Category = Field(default=None, description="Название категории")
    status: PodcastStatus = Field(default=None, description="Новый статус подкаста")


class EpisodePatch(Patch):
    number: Number = Field(default=None, description="Уникальный номер выпуска")
    title: Text = Field(default=None, description="Название выпуска")
    description: Description | None = Field(None, description="Описание, null очищает значение")
    durationSeconds: Duration = Field(default=None, description="Длительность в секундах")
    audioUrl: Audio = Field(default=None, description="HTTP(S)-ссылка на аудиофайл")
    status: EpisodeStatus = Field(default=None, description="Новый статус выпуска")


class UserPatch(Patch):
    fullName: Text = Field(default=None, description="Полное имя")
    isBlocked: StrictBool = Field(default=None, description="Состояние блокировки")


class OperatorPatch(UserPatch):
    password: Password = Field(default=None, description="Новый пароль оператора")


class Identity(BaseModel):
    id: UUID = Field(description="Идентификатор учётной записи")
    email: str = Field(description="Адрес электронной почты")
    fullName: str = Field(description="Полное имя")
    role: Role = Field(description="Роль учётной записи")


class Profile(Identity):
    emailConfirmed: bool = Field(description="Признак подтверждения email")


class Account(Profile):
    isBlocked: bool = Field(description="Признак блокировки")
    createdAt: datetime = Field(description="Дата создания в UTC")


class Podcast(BaseModel):
    id: UUID = Field(description="Идентификатор подкаста")
    title: str = Field(description="Название подкаста")
    description: str | None = Field(description="Описание подкаста")
    host: str = Field(description="Имя ведущего")
    category: str = Field(description="Название категории")
    status: PodcastStatus = Field(description="Текущий статус подкаста")
    episodesCount: int = Field(description="Количество опубликованных выпусков")
    createdAt: datetime = Field(description="Дата добавления в UTC")


class PodcastDetail(Podcast):
    subscribed: bool | None = Field(description="Наличие подписки, null для гостя")


class Episode(BaseModel):
    id: UUID = Field(description="Идентификатор выпуска")
    podcastId: UUID = Field(description="Идентификатор подкаста")
    number: int = Field(description="Номер в пределах подкаста")
    title: str = Field(description="Название выпуска")
    description: str | None = Field(description="Описание выпуска")
    durationSeconds: int = Field(description="Длительность в секундах")
    audioUrl: str = Field(description="HTTP(S)-ссылка на аудиофайл")
    status: EpisodeStatus = Field(description="Статус выпуска")
    publishedAt: datetime | None = Field(description="Дата публикации в UTC, null у черновика")


class FeedItem(Episode):
    podcastTitle: str = Field(description="Название подкаста")


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Registered(BaseModel):
    accountId: UUID = Field(description="Идентификатор новой учётной записи")
    email: str = Field(description="Нормализованный email")


class Confirmed(BaseModel):
    emailConfirmed: Literal[True] = Field(description="Email подтверждён")


class Changed(BaseModel):
    passwordChanged: Literal[True] = Field(description="Пароль заменён")


class Logout(BaseModel):
    loggedOut: Literal[True] = Field(description="Сеанс завершён")


class Deleted(BaseModel):
    deleted: Literal[True] = Field(description="Запись удалена")


class Subscribed(BaseModel):
    podcastId: UUID = Field(description="Идентификатор подкаста")
    subscribedAt: datetime = Field(description="Дата оформления подписки в UTC")


class Unsubscribed(BaseModel):
    unsubscribed: Literal[True] = Field(description="Подписка удалена")


T = TypeVar("T")


class Result(BaseModel, Generic[T]):
    data: T = Field(description="Результат операции")


class ErrorDetail(BaseModel):
    field: str = Field(description="Путь к полю запроса")
    message: str = Field(description="Причина ошибки поля")


class ErrorData(BaseModel):
    code: str = Field(description="Машинный код ошибки")
    message: str = Field(description="Сообщение об ошибке")
    details: list[ErrorDetail] = Field(description="Подробности проверки полей")


class Error(BaseModel):
    error: ErrorData
