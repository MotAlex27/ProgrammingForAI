from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.feed import router as feed_router
from app.api.search import router as search_router
from app.db.database import init_db
from app.repositories.post_repository import PostRepository
from app.search.encoder import SentenceTransformerEncoder
from app.services.feed import FeedService
from app.services.search import SearchService
from app.api.week09 import router as week09_router
from app.moderation import ClassifierSpamFilter, LLMSpamFilter
from app.services.funnyfy import FunnyfyService
from app.services.moderation import ModerationService
import os


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    posts = PostRepository().list_all()
    app.state.search_service = SearchService(posts, SentenceTransformerEncoder())
    app.state.feed_service = FeedService()
    classifier_filter = ClassifierSpamFilter()
    llm_filter = LLMSpamFilter()
    app.state.moderation_service = ModerationService(classifier_filter, llm_filter)
    app.state.funnyfy_service = FunnyfyService()
    spam_filter = os.getenv("SPAM_FILTER", "classifier").strip().lower()
    app.state.active_spam_filter = (
        classifier_filter if spam_filter == "classifier"
        else llm_filter if spam_filter == "llm"
        else None
    )
    yield


app = FastAPI(title="InstaKill", lifespan=lifespan)
app.include_router(search_router)
app.include_router(feed_router)
app.include_router(week09_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
