from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import AIClient, get_ai_client
from app.config import Settings, get_settings
from app.database import get_db
from app.models import Message, User, utc_now
from app.routers.conversations import get_owned_conversation
from app.schemas import ChatResponse, ConversationOut, MessageCreate, MessageOut
from app.security import get_current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])

TITLE_LENGTH = 40


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = get_owned_conversation(conversation_id, user, db)
    return conversation.messages


@router.post("/{conversation_id}/message", response_model=ChatResponse)
def send_message(
    conversation_id: int,
    body: MessageCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai: AIClient = Depends(get_ai_client),
    settings: Settings = Depends(get_settings),
):
    conversation = get_owned_conversation(conversation_id, user, db)
    content = body.content  # already stripped by the schema

    # The last few messages give the model context for follow-up questions.
    recent = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.id.desc())
        .limit(settings.history_limit)
    ).all()
    history = [{"role": m.role, "content": m.content} for m in reversed(recent)]
    history.append({"role": "user", "content": content})

    # Ask the AI before saving anything: if it fails, the conversation isn't
    # left with a question that has no answer.
    reply = ai.reply(history)

    user_message = Message(conversation_id=conversation.id, role="user", content=content)
    assistant_message = Message(conversation_id=conversation.id, role="assistant", content=reply)
    db.add_all([user_message, assistant_message])

    if conversation.title == "New chat" and not recent:
        conversation.title = _title_from(content)
    conversation.updated_at = utc_now()

    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)
    db.refresh(conversation)

    return ChatResponse(
        user_message=MessageOut.model_validate(user_message),
        assistant_message=MessageOut.model_validate(assistant_message),
        conversation=ConversationOut.model_validate(conversation),
    )


def _title_from(text: str) -> str:
    """Uses the start of the first message as the chat title, like ChatGPT's sidebar."""
    single_line = " ".join(text.split())
    if len(single_line) <= TITLE_LENGTH:
        return single_line
    return single_line[:TITLE_LENGTH].rsplit(" ", 1)[0] + "…"
