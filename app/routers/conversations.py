from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Conversation, User
from app.schemas import ConversationCreate, ConversationOut, ConversationUpdate
from app.security import get_current_user

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def get_owned_conversation(conversation_id: int, user: User, db: Session) -> Conversation:
    """Loads a conversation that belongs to `user`.

    Someone else's conversation gives the same 404 as a missing one,
    so ids from other accounts can't be probed.
    """
    conversation = db.scalar(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id)
    )
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return conversation


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(
    body: ConversationCreate | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    title = (body.title or "").strip() if body else ""
    conversation = Conversation(user_id=user.id, title=title or "New chat")
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("", response_model=list[ConversationOut])
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    ).all()


@router.patch("/{conversation_id}", response_model=ConversationOut)
def rename_conversation(
    conversation_id: int,
    body: ConversationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = get_owned_conversation(conversation_id, user, db)
    # Renaming doesn't count as activity, so the chat keeps its place in the list.
    conversation.title = body.title
    db.commit()
    db.refresh(conversation)
    return conversation


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.delete(get_owned_conversation(conversation_id, user, db))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
