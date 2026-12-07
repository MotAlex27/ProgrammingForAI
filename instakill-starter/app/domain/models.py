"""Domain schema: User and Post. Pydantic models mirroring the SQL DDL in app/db/database.py."""
from datetime import datetime

from typing import Literal

from pydantic import BaseModel


class User(BaseModel):
    id: int | None = None
    username: str
    created_at: datetime | None = None


class Post(BaseModel):
    id: int | None = None
    user_id: int
    content: str
    spam_status: Literal["ok", "spam", "unchecked"] = "unchecked"
    created_at: datetime | None = None
