"""Actions that send an HTTP request, including Telegram."""

from ifthendo.adapters.http_actions.http_request import HttpRequestExecutor
from ifthendo.adapters.http_actions.telegram import TelegramExecutor

__all__ = ["HttpRequestExecutor", "TelegramExecutor"]
