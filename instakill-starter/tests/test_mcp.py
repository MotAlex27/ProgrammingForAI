import pytest

from mcp import Client

from app.mcp_server import create_mcp_server


class FakeSearch:
    def search(self, query, limit):
        return [{"post_id": 1, "user_id": 2, "content": "fake", "score": 0.9}]


class FakeFeed:
    def get_feed(self, user_id, limit, strategy):
        return {"user_id": user_id, "strategy": strategy, "posts": []}


class FakeFunnyfy:
    def funnyfy(self, text):
        return {"original": text, "rewritten": "fake", "style": "pun", "model": "fake"}


class FakeModeration:
    def check_both(self, text):
        return {"classifier": {"verdict": {"is_spam": False}, "latency_ms": 1}}


class FakePostService:
    def __init__(self):
        self.saved = []

    def create_post(self, user_id, content):
        from app.domain.models import Post

        post = Post(id=99, user_id=user_id, content=content, spam_status="ok")
        self.saved.append(post)
        return post


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    post_service = FakePostService()
    server = create_mcp_server(
        search_service=FakeSearch(),
        feed_service=FakeFeed(),
        funnyfy_service=FakeFunnyfy(),
        moderation_service=FakeModeration(),
        post_service=post_service,
        demo_user_id=7,
    )
    async with Client(server, raise_exceptions=True) as client:
        yield client, post_service


@pytest.mark.anyio
async def test_lists_exact_tools_and_annotations(client):
    mcp_client, _ = client
    result = await mcp_client.list_tools()
    tools = {tool.name: tool for tool in result.tools}

    assert set(tools) == {
        "search_posts",
        "get_feed",
        "funnyfy",
        "check_spam",
        "create_post",
    }
    assert tools["search_posts"].annotations.read_only_hint is True
    assert tools["get_feed"].annotations.read_only_hint is True
    assert tools["funnyfy"].annotations.read_only_hint is True
    assert tools["check_spam"].annotations.read_only_hint is True
    assert tools["create_post"].annotations.read_only_hint is False
    for tool in tools.values():
        assert "user_id" not in tool.input_schema["properties"]


@pytest.mark.anyio
async def test_create_post_saves_for_demo_user(client):
    mcp_client, post_service = client
    result = await mcp_client.call_tool("create_post", {"content": "hello"})

    assert result.is_error is False
    assert len(post_service.saved) == 1
    assert post_service.saved[0].user_id == 7


@pytest.mark.anyio
async def test_funnyfy_unavailable_returns_clean_error():
    from app.services.funnyfy import FunnyfyLLMError

    class UnavailableFunnyfy:
        def funnyfy(self, text):
            raise FunnyfyLLMError(503, "LLM server is unreachable or timed out.")

    server = create_mcp_server(
        funnyfy_service=UnavailableFunnyfy(),
        demo_user_id=7,
    )
    async with Client(server, raise_exceptions=True) as mcp_client:
        result = await mcp_client.call_tool("funnyfy", {"text": "hello"})

    assert result.is_error is True
    assert "LLM server" in result.content[0].text
