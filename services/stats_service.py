"""Aggregated figures for the dashboard."""
from datetime import date
from typing import Callable

from database import book_db
from models import DashboardStats


class StatsService:
    def __init__(self, today_fn: Callable[[], date] = date.today):
        self._today_fn = today_fn

    def get_stats(self) -> DashboardStats:
        return book_db.get_dashboard_stats(self._today_fn().isoformat())
