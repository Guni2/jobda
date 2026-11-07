import logging

from jobda.chat.router.base import Route, RouteDecision, Router
from jobda.chat.router.fallback import FallbackRouter
from jobda.chat.router.jev import JevRouter
from jobda.chat.router.llm import LLMRouter, RouteOut
from jobda.config import Settings
from jobda.llm.base import LLMClient

__all__ = ["LLMRouter", "Route", "RouteDecision", "RouteOut", "Router", "make_router",
           "warn_missing_jev_key"]


def warn_missing_jev_key(settings: Settings) -> bool:
    missing = settings.router == "jev" and (
        settings.jev_api_key is None or not settings.jev_api_key.get_secret_value().strip())
    if missing:
        logging.getLogger(__name__).warning("JEV_API_KEY is missing; using LLM router")
    return missing


def make_router(settings: Settings, llm: LLMClient) -> Router:
    fallback = LLMRouter(llm)
    if settings.router == "llm" or warn_missing_jev_key(settings):
        return fallback
    return FallbackRouter(JevRouter(settings), fallback, settings.router_confidence_threshold)
