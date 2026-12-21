"""Application behavior for operations involving posts."""

from app.db.database import get_connection
from app.domain.models import Post, User
from app.repositories.post_repository import PostRepository


def ensure_post_belongs_to_user(post: Post, user: User) -> None:
    """Raise ValueError unless the persisted user owns the post."""
    if user.id is None or post.user_id != user.id:
        raise ValueError("Post does not belong to the specified user.")


class PostService:
    def __init__(
        self,
        repository: PostRepository | None = None,
        spam_filter: object | None = None,
    ) -> None:
        self._repository = repository or PostRepository()
        self._spam_filter = spam_filter

    @staticmethod
    def _verdict_status(verdict: object) -> str:
        if verdict is None:
            return "unchecked"
        if isinstance(verdict, dict):
            is_spam = bool(verdict.get("is_spam"))
        else:
            is_spam = bool(getattr(verdict, "is_spam", False))
        return "spam" if is_spam else "ok"

    def create_post(self, user_id: int, content: str) -> Post:
        with get_connection() as connection:
            exists = connection.execute(
                "SELECT 1 FROM user WHERE id = ?", (user_id,)
            ).fetchone()
        if not exists:
            raise LookupError(f"User {user_id} was not found.")

        spam_status = "unchecked"
        if self._spam_filter is not None:
            try:
                spam_status = self._verdict_status(self._spam_filter.check(content))
            except Exception:
                spam_status = "unchecked"
        return self._repository.create(user_id, content, spam_status)
