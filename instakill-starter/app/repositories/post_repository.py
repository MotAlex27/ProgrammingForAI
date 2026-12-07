"""SQLite repository for reading posts used to build the search index."""

from app.db.database import get_connection
from app.domain.models import Post


def _ensure_post_moderation_columns(connection) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(post)")}
    if "spam_status" not in columns:
        connection.execute(
            "ALTER TABLE post ADD COLUMN spam_status TEXT "
            "NOT NULL DEFAULT 'unchecked'"
        )
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(post)")}
    if "created_at" not in columns:
        connection.execute("ALTER TABLE post ADD COLUMN created_at TEXT")
        connection.execute(
            "UPDATE post SET created_at = datetime('now') "
            "WHERE created_at IS NULL"
        )


class PostRepository:
    def list_all(self) -> list[Post]:
        with get_connection() as connection:
            _ensure_post_moderation_columns(connection)
            rows = connection.execute(
                "SELECT id, user_id, content, spam_status, created_at FROM post ORDER BY id"
            ).fetchall()
        return [Post.model_validate(dict(row)) for row in rows]

    def create(self, user_id: int, content: str, spam_status: str = "unchecked") -> Post:
        with get_connection() as connection:
            _ensure_post_moderation_columns(connection)
            cursor = connection.execute(
                "INSERT INTO post (user_id, content, spam_status) VALUES (?, ?, ?)",
                (user_id, content, spam_status),
            )
            connection.commit()
            row = connection.execute(
                "SELECT id, user_id, content, spam_status, created_at "
                "FROM post WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        if row is None:
            raise LookupError("Post could not be created.")
        return Post.model_validate(dict(row))

    def get(self, post_id: int) -> Post | None:
        with get_connection() as connection:
            _ensure_post_moderation_columns(connection)
            row = connection.execute(
                "SELECT id, user_id, content, spam_status, created_at "
                "FROM post WHERE id = ?", (post_id,)
            ).fetchone()
        return None if row is None else Post.model_validate(dict(row))

    def update_content(self, post_id: int, content: str, spam_status: str) -> Post | None:
        with get_connection() as connection:
            _ensure_post_moderation_columns(connection)
            connection.execute(
                "UPDATE post SET content = ?, spam_status = ? WHERE id = ?",
                (content, spam_status, post_id),
            )
            connection.commit()
            row = connection.execute(
                "SELECT id, user_id, content, spam_status, created_at "
                "FROM post WHERE id = ?", (post_id,)
            ).fetchone()
        return None if row is None else Post.model_validate(dict(row))
