"""Request and response bodies. These define the JSON the Android app sees."""

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

# bcrypt only looks at the first 72 bytes of a password, so longer ones are refused
# instead of being silently truncated.
BCRYPT_MAX_BYTES = 72


def _strip_and_require_text(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be blank")
    return value


def _fits_bcrypt(value: str) -> str:
    if len(value.encode()) > BCRYPT_MAX_BYTES:
        raise ValueError(f"must be at most {BCRYPT_MAX_BYTES} bytes")
    return value


def _as_utc(value: datetime) -> datetime:
    # SQLite drops the timezone, so stored times come back naive. They are always UTC,
    # and saying so in the JSON ("...Z") lets clients convert them to local time.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


NonBlankStr = Annotated[str, AfterValidator(_strip_and_require_text)]
UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=8, max_length=BCRYPT_MAX_BYTES), AfterValidator(_fits_bcrypt)]
    name: Annotated[NonBlankStr, Field(min_length=1, max_length=100)]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=256)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    created_at: UtcDatetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)


class ConversationUpdate(BaseModel):
    title: Annotated[NonBlankStr, Field(min_length=1, max_length=200)]


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: UtcDatetime
    updated_at: UtcDatetime


class MessageCreate(BaseModel):
    content: Annotated[NonBlankStr, Field(min_length=1, max_length=8000)]


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: UtcDatetime


class ChatResponse(BaseModel):
    """Returned after sending a message: the saved question and the AI's reply."""

    user_message: MessageOut
    assistant_message: MessageOut
    conversation: ConversationOut
