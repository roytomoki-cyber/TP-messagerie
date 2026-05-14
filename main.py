from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional, List

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, EmailStr, field_validator
from sqlmodel import Field, Session, SQLModel, create_engine, select, func


# Partie 1 -- Mise en place du projet

# Modèle SQLModel : Utilisateur 
class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    email: str

# Modèle SQLModel : Message
class Message(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    sender_id: int = Field(foreign_key="user.id")
    receiver_id: int = Field(foreign_key="user.id")
    subject: str
    body: str
    sent_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_read: bool = Field(default=False)


# Création de la base de données 

# Connexion à la base SQLite
DATABASE_URL = "sqlite:///./messagerie.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

# Initialisation automatique au démarrage du serveur 
@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(
    title="Messagerie",
    description="TP backend FastAPI : envoi de messages entre utilisateurs",
    lifespan=lifespan,
)


# Partie 2 -- Définition des schémas

class UserCreate(BaseModel):
    username: str
    email: EmailStr  

class UserRead(BaseModel):
    id: int
    username: str
    email: str


class MessageCreate(BaseModel):
    sender_id: int
    receiver_id: int
    subject: str
    body: str

    @field_validator("subject", "body")
    @classmethod
    def not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("ce champ ne peut pas être vide")
        return value


class MessageRead(BaseModel):
    id: int
    sender_id: int
    receiver_id: int
    subject: str
    body: str
    sent_at: datetime
    is_read: bool


# Partie 3 -- API utilisateurs

@app.post("/users", response_model=UserRead, status_code=201)
def create_user(user: UserCreate):
    with Session(engine) as session:
        existing = session.exec(
            select(User).where(User.username == user.username)          
        ).first()
        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"Le nom d'utilisateur '{user.username}' est déjà pris",     # username doit être unique
            )
        db_user = User(username=user.username, email=user.email)
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
        return db_user


@app.get("/users", response_model=List[UserRead])
def list_users():
    with Session(engine) as session:
        return session.exec(select(User)).all()


@app.get("/users/{user_id}", response_model=UserRead)
def get_user(user_id: int):
    with Session(engine) as session:
        user = session.get(User, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        return user


# Partie 4 -- API messages

@app.post("/messages", response_model=MessageRead, status_code=201)
def send_message(message: MessageCreate):
    if message.sender_id == message.receiver_id:
        raise HTTPException(
            status_code=400,
            detail="Impossible de s'envoyer un message à soi-même",
        )
    with Session(engine) as session:
        sender = session.get(User, message.sender_id)
        if not sender:
            raise HTTPException(status_code=404, detail="Expéditeur introuvable")
        receiver = session.get(User, message.receiver_id)
        if not receiver:
            raise HTTPException(status_code=404, detail="Destinataire introuvable")

        db_message = Message(
            sender_id=message.sender_id,
            receiver_id=message.receiver_id,
            subject=message.subject,
            body=message.body,
        )
        session.add(db_message)
        session.commit()
        session.refresh(db_message)
        return db_message



@app.get("/users/{user_id}/sent", response_model=List[MessageRead])
def get_sent_messages(user_id: int):
    with Session(engine) as session:
        user = session.get(User, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        query = (
            select(Message)
            .where(Message.sender_id == user_id)
            .order_by(Message.sent_at.desc())
        )
        return session.exec(query).all()


@app.get("/messages/{message_id}", response_model=MessageRead)
def get_message(message_id: int):
    with Session(engine) as session:
        message = session.get(Message, message_id)
        if not message:
            raise HTTPException(status_code=404, detail="Message introuvable")
        return message


@app.patch("/messages/{message_id}/read", response_model=MessageRead)
def mark_as_read(message_id: int):
    with Session(engine) as session:
        message = session.get(Message, message_id)
        if not message:
            raise HTTPException(status_code=404, detail="Message introuvable")
        message.is_read = True
        session.add(message)
        session.commit()
        session.refresh(message)
        return message


"""
Partie 5 -- Filtres et améliorations HTTP
    - filtre pour ne voir que les non-lus
    - recherche d'un message dans le sujet
    - pagination 
"""

@app.get("/users/{user_id}/inbox", response_model=List[MessageRead])
def get_inbox(
    user_id: int,
    unread_only: bool = Query(False, description="N'afficher que les messages non lus"),
    search: Optional[str] = Query(None, description="Rechercher un mot-clé dans le sujet"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):

    with Session(engine) as session:
        user = session.get(User, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        query = select(Message).where(Message.receiver_id == user_id)
        if unread_only:
            query = query.where(Message.is_read == False) 
        if search:
            query = query.where(Message.subject.contains(search))
        query = query.order_by(Message.sent_at.desc()).limit(limit).offset(offset)

        return session.exec(query).all()
