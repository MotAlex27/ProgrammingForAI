"""Standalone MCP server for the InstaKill tools."""

from __future__ import annotations

import os
from typing import Annotated, Literal

from pydantic import Field

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from app.db.database import init_db
from app.repositories.post_repository import PostRepository
from app.search.encoder import SentenceTransformerEncoder
from app.services.feed import FeedService
from app.services.funnyfy import FunnyfyLLMError, FunnyfyService
from app.services.moderation import ModerationService
from app.services.posts import PostService
from app.services.search import SearchService
from app.moderation import ClassifierSpamFilter, LLMSpamFilter


def _allowed_hosts() -> list[str]:
    hosts = ["localhost:*", "127.0.0.1:*"]
    extra = os.getenv("MCP_ALLOWED_HOSTS", "")
    for host in extra.split(","):
        host = host.strip()
        if host:
            hosts.append(host)
            if "*" not in host:
                hosts.append(f"{host}:*")
    return list(dict.fromkeys(hosts))


def _allowed_origins() -> list[str]:
    return [
        origin.strip()
        for origin in os.getenv("MCP_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    ]


def _port() -> int:
    value = os.getenv("MCP_PORT", "8001")
    try:
        port = int(value)
    except ValueError as error:
        raise ValueError("MCP_PORT must be an integer from 1 to 65535.") from error
    if not 1 <= port <= 65535:
        raise ValueError("MCP_PORT must be an integer from 1 to 65535.")
    return port


def _demo_user_id() -> int:
    value = os.getenv("MCP_USER_ID", "").strip()
    if not value:
        raise ToolError("MCP_USER_ID is not configured.")
    try:
        user_id = int(value)
    except ValueError as error:
        raise ToolError("MCP_USER_ID must be a positive integer.") from error
    if user_id < 1:
        raise ToolError("MCP_USER_ID must be a positive integer.")
    return user_id


def create_mcp_server(
    *,
    search_service: object | None = None,
    feed_service: object | None = None,
    funnyfy_service: object | None = None,
    moderation_service: object | None = None,
    post_service: object | None = None,
    post_repository: PostRepository | None = None,
    demo_user_id: int | None = None,
) -> MCPServer:
    mcp = MCPServer("InstaKill")

    def get_search_service() -> object:
        if search_service is not None:
            return search_service
        init_db()
        from app.repositories.post_repository import PostRepository

        posts = PostRepository().list_all()
        return SearchService(posts, SentenceTransformerEncoder())

    def get_feed_service() -> object:
        return feed_service if feed_service is not None else FeedService()

    def get_funnyfy_service() -> object:
        return funnyfy_service if funnyfy_service is not None else FunnyfyService()

    def get_moderation_service() -> object:
        if moderation_service is not None:
            return moderation_service
        return ModerationService(ClassifierSpamFilter(), LLMSpamFilter())

    def get_post_service() -> object:
        if post_service is not None:
            return post_service
        spam_filter = None
        spam_choice = os.getenv("SPAM_FILTER", "classifier").strip().lower()
        if spam_choice == "classifier":
            spam_filter = ClassifierSpamFilter()
        elif spam_choice == "llm":
            spam_filter = LLMSpamFilter()
        return PostService(post_repository, spam_filter)

    @mcp.tool(
        title="Search posts",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def search_posts(
        query: Annotated[
            str,
            Field(
                min_length=1,
                max_length=200,
                description="Text to search for in post content.",
            ),
        ],
        limit: Annotated[
            int,
            Field(ge=1, le=20, description="Maximum number of posts to return."),
        ],
    ) -> object:
        """Search seeded posts by semantic similarity."""
        if not query.strip():
            raise ToolError("Query must not be blank.")
        try:
            return get_search_service().search(query.strip(), limit)
        except Exception as error:
            raise ToolError("Post search failed.") from error

    @mcp.tool(
        title="Get feed",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def get_feed(
        strategy: Literal["for_you", "chronological", "learned"] = "for_you",
        limit: Annotated[
            int,
            Field(ge=1, le=50, description="Maximum number of feed posts."),
        ] = 20,
    ) -> object:
        """Get the demo user's feed using an allowed ranking strategy."""
        user_id = demo_user_id if demo_user_id is not None else _demo_user_id()
        try:
            return get_feed_service().get_feed(user_id, limit, strategy)
        except LookupError as error:
            raise ToolError(str(error)) from error
        except Exception as error:
            raise ToolError("Feed could not be loaded.") from error

    @mcp.tool(
        title="Rewrite text as funny",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def funnyfy(
        text: Annotated[
            str,
            Field(min_length=1, max_length=500, description="Post text to rewrite."),
        ],
    ) -> object:
        """Rewrite text in a funny style without saving a post."""
        if not text.strip():
            raise ToolError("Text must not be blank.")
        try:
            return get_funnyfy_service().funnyfy(text)
        except FunnyfyLLMError as error:
            raise ToolError(str(error)) from error
        except Exception as error:
            raise ToolError("Text rewrite failed.") from error

    @mcp.tool(
        title="Check spam",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def check_spam(
        text: Annotated[
            str,
            Field(min_length=1, max_length=500, description="Post text to check."),
        ],
    ) -> object:
        """Check text with the configured classifier and LLM moderation services."""
        if not text.strip():
            raise ToolError("Text must not be blank.")
        try:
            return get_moderation_service().check_both(text)
        except Exception as error:
            raise ToolError("Moderation check failed.") from error

    @mcp.tool(
        title="Create post",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=False,
        ),
    )
    def create_post(
        content: Annotated[
            str,
            Field(
                min_length=1,
                max_length=1000,
                description="Post content to store for the configured demo user.",
            ),
        ],
    ) -> object:
        """Create a post for the demo user and store its spam status."""
        if not content.strip():
            raise ToolError("Content must not be blank.")
        user_id = demo_user_id if demo_user_id is not None else _demo_user_id()
        try:
            post = get_post_service().create_post(user_id, content)
            return post.model_dump(mode="json")
        except LookupError as error:
            raise ToolError(str(error)) from error
        except Exception as error:
            raise ToolError("Post could not be created.") from error

    return mcp


mcp = create_mcp_server()


def main() -> None:
    security = TransportSecuritySettings(
        allowed_hosts=_allowed_hosts(),
        allowed_origins=_allowed_origins(),
    )
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=_port(),
        streamable_http_path="/mcp",
        transport_security=security,
    )


if __name__ == "__main__":
    main()
