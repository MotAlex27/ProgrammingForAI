from __future__ import annotations

import time
from typing import Any

from app.moderation import SpamFilter


class ModerationService:
    def __init__(self, classifier: SpamFilter, llm: SpamFilter) -> None:
        self.classifier = classifier
        self.llm = llm

    @staticmethod
    def _run(
        filter_: SpamFilter, text: str, include_details: bool = False
    ) -> tuple[dict[str, Any], int]:
        start = time.perf_counter()
        try:
            verdict = filter_.check(text)
        except Exception:
            verdict = None
        latency_ms = round((time.perf_counter() - start) * 1000)
        if verdict is None:
            return {"verdict": None}, latency_ms
        if isinstance(verdict, dict):
            is_spam = bool(verdict.get("is_spam"))
            category = verdict.get("category")
            reason = verdict.get("reason")
        else:
            is_spam = bool(getattr(verdict, "is_spam", False))
            category = getattr(verdict, "category", None)
            reason = getattr(verdict, "reason", None)
        result: dict[str, Any] = {"verdict": {"is_spam": is_spam}}
        if include_details:
            result["verdict"]["category"] = category
            result["verdict"]["reason"] = reason
        return result, latency_ms

    def check_both(self, text: str) -> dict[str, Any]:
        classifier, classifier_ms = self._run(self.classifier, text)
        llm, llm_ms = self._run(self.llm, text, include_details=True)
        return {
            "classifier": {**classifier, "latency_ms": classifier_ms},
            "llm": {**llm, "latency_ms": llm_ms},
        }

    def active_check(self, text: str) -> str:
        verdict = self.classifier.check(text)
        if verdict is None:
            return "unchecked"
        return "spam" if verdict.is_spam else "ok"
