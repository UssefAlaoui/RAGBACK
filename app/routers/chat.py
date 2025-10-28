import json
from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.database.database import get_db
from app.models.chat import Chat
from app.models.chat_message import ChatMessage
from app.models.user import User
from app.models.source import Source
from app.schemas.chat import (
    ChatCreate,
    ChatRead,
    ChatWithMessagesRead,
    ChatListRead,
    ChatMessageCreate,
    ChatMessageRead
)
from app.core.security import get_current_user

router = APIRouter()


@router.get("/", response_model=ChatListRead)
def list_chats(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Liste des conversations de l'utilisateur"""
    chats = (
        db.query(Chat)
        .options(
            selectinload(Chat.source),
            selectinload(Chat.user),
            selectinload(Chat.messages)
        )
        .filter(Chat.user_id == current_user.id)
        .offset(skip)
        .limit(limit)
        .all()
    )

    # Convertir en format de réponse
    chat_reads = []
    for chat in chats:
        chat_read = ChatRead(
            id=chat.id,
            title=chat.title,
            created_at=chat.created_at,
            updated_at=chat.updated_at,
            user_id=chat.user_id,
            source_id=chat.source_id,
            source_name=chat.source.name if chat.source else None,
            user_email=chat.user.email if chat.user else None
        )
        chat_reads.append(chat_read)

    return ChatListRead(chats=chat_reads, total=len(chat_reads))


@router.post("/", response_model=ChatRead, status_code=status.HTTP_201_CREATED)
def create_chat(
    payload: ChatCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Créer une nouvelle conversation"""
    try:
        # Vérifier que la source existe
        source = db.query(Source).filter(Source.id == payload.source_id).first()
        if not source:
            raise HTTPException(status_code=404, detail="Source non trouvée")

        # Générer un titre par défaut si non fourni
        title = payload.title or f"Chat avec {source.name}"

        chat = Chat(
            title=title,
            user_id=current_user.id,
            source_id=payload.source_id
        )
        db.add(chat)
        db.commit()
        db.refresh(chat)

        return ChatRead(
            id=chat.id,
            title=chat.title,
            created_at=chat.created_at,
            updated_at=chat.updated_at,
            user_id=chat.user_id,
            source_id=chat.source_id,
            source_name=source.name,
            user_email=current_user.email
        )
    except Exception as e:
        # Log détaillé pour débogage
        import traceback
        print(f"Erreur lors de la création du chat: {e}")
        print(f"Payload reçu: {payload}")
        print(f"User: {current_user.email} (ID: {current_user.id})")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erreur interne: {str(e)}")


@router.get("/{chat_id}", response_model=ChatWithMessagesRead)
def get_chat(
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Récupérer une conversation avec ses messages"""
    chat = (
        db.query(Chat)
        .options(
            selectinload(Chat.source),
            selectinload(Chat.user),
            selectinload(Chat.messages).selectinload(ChatMessage.user)
        )
        .filter(Chat.id == chat_id, Chat.user_id == current_user.id)
        .first()
    )

    if not chat:
        raise HTTPException(status_code=404, detail="Conversation non trouvée")

    # Convertir les messages
    messages_read = []
    for msg in chat.messages:
        messages_read.append(ChatMessageRead(
            id=msg.id,
            content=msg.content,
            message_type=msg.message_type,
            created_at=msg.created_at,
            chat_id=msg.chat_id,
            user_id=msg.user_id
        ))

    return ChatWithMessagesRead(
        id=chat.id,
        title=chat.title,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        user_id=chat.user_id,
        source_id=chat.source_id,
        source_name=chat.source.name if chat.source else None,
        user_email=chat.user.email if chat.user else None,
        messages=messages_read
    )


@router.get("/{chat_id}/messages/", response_model=List[ChatMessageRead])
def get_chat_messages(
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Récupérer les messages d'une conversation"""
    # Vérifier que la conversation appartient à l'utilisateur
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Conversation non trouvée")

    messages = (
        db.query(ChatMessage)
        .options(selectinload(ChatMessage.user))
        .filter(ChatMessage.chat_id == chat_id)
        .order_by(ChatMessage.created_at)
        .all()
    )

    return [
        ChatMessageRead(
            id=msg.id,
            content=msg.content,
            message_type=msg.message_type,
            created_at=msg.created_at,
            chat_id=msg.chat_id,
            user_id=msg.user_id
        )
        for msg in messages
    ]


@router.post("/{chat_id}/messages/", response_model=ChatMessageRead, status_code=status.HTTP_201_CREATED)
def create_chat_message(
    chat_id: int,
    payload: ChatMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Ajouter un message à une conversation"""
    # Vérifier que la conversation existe et appartient à l'utilisateur
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Conversation non trouvée")

    message = ChatMessage(
        content=payload.content,
        message_type=payload.message_type,
        chat_id=chat_id,
        user_id=current_user.id,
        message_metadata=payload.message_metadata
    )

    # Mettre à jour la date de modification de la conversation
    chat.updated_at = datetime.utcnow()

    db.add(message)
    db.commit()
    db.refresh(message)

    return ChatMessageRead(
        id=message.id,
        content=message.content,
        message_type=message.message_type,
        created_at=message.created_at,
        chat_id=message.chat_id,
        user_id=message.user_id
    )


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat(
    chat_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Supprimer une conversation"""
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Conversation non trouvée")

    db.delete(chat)
    db.commit()
    return None
