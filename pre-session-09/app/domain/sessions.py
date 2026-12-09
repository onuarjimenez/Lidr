"""Estado conversacional: historial (ventana deslizante) y memoria del proyecto.

El estado vive en un diccionario del proceso. Se acepta esa volatilidad en esta fase:
un reinicio borra las sesiones y no se comparte entre varios procesos. La persistencia
queda fuera del ejercicio. Para limitar la memoria se descarta la sesión menos usada.
"""

import asyncio
from collections import OrderedDict, deque
from uuid import uuid4

from pydantic import BaseModel, Field

from app.domain.ports import ChatMessage

MAX_TECHNOLOGIES = 30


class ProjectMetadata(BaseModel):
    """Hechos del proyecto. No dependen de la ventana del historial."""

    project_name: str | None = Field(default=None, max_length=200)
    assumed_team_size: int | None = Field(default=None, ge=1, le=1000)
    mentioned_technologies: list[str] = Field(default_factory=list)
    agreed_scope: str | None = Field(default=None, max_length=4000)

    def merge(self, new: "ProjectMetadata") -> "ProjectMetadata":
        """Un dato nuevo sustituye al anterior; un dato ausente no borra nada."""
        technologies = {name.casefold(): name for name in self.mentioned_technologies}
        for name in new.mentioned_technologies:
            technologies.setdefault(name.casefold(), name)
        data = self.model_dump() | new.model_dump(exclude_none=True)
        data["mentioned_technologies"] = list(technologies.values())[:MAX_TECHNOLOGIES]
        return ProjectMetadata(**data)


class ConversationHistory:
    """Pares user+assistant. `max_turns` incluye el turno que se está enviando."""

    def __init__(self, max_turns: int) -> None:
        self._turns: deque[tuple[str, str]] = deque(maxlen=max_turns - 1)

    def __len__(self) -> int:
        return len(self._turns)

    def add_turn(self, user: str, assistant: str) -> None:
        self._turns.append((user, assistant))

    def to_messages_list(self, system: str, user: str) -> list[ChatMessage]:
        messages = [ChatMessage("system", system)]
        for previous_user, previous_assistant in self._turns:
            messages.append(ChatMessage("user", previous_user))
            messages.append(ChatMessage("assistant", previous_assistant))
        messages.append(ChatMessage("user", user))
        return messages


class Session:
    def __init__(self, max_turns: int) -> None:
        self.history = ConversationHistory(max_turns)
        self.metadata = ProjectMetadata()
        self.turn_count = 0
        self.last_turn: dict | None = None
        # Evita que dos peticiones simultáneas de la misma sesión se pisen.
        self.lock = asyncio.Lock()


class SessionStore:
    def __init__(self, max_sessions: int = 100) -> None:
        self._sessions: OrderedDict[str, Session] = OrderedDict()
        self._max_sessions = max_sessions

    def create(self, max_turns: int) -> str:
        session_id = str(uuid4())
        self._sessions[session_id] = Session(max_turns)
        if len(self._sessions) > self._max_sessions:
            self._sessions.popitem(last=False)
        return session_id

    def get(self, session_id: str) -> Session | None:
        session = self._sessions.get(session_id)
        if session is not None:
            self._sessions.move_to_end(session_id)
        return session
