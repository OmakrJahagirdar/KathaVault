"""Wires the individual services together so the GUI receives one object."""
from dataclasses import dataclass
from datetime import date
from typing import Callable

from services.book_service import BookService
from services.copy_service import CopyService
from services.issue_service import IssueService
from services.settings_service import SettingsService
from services.stats_service import StatsService


@dataclass(frozen=True)
class Services:
    books: BookService
    issues: IssueService
    copies: CopyService
    stats: StatsService
    settings: SettingsService

    @classmethod
    def create(cls, today_fn: Callable[[], date] = date.today) -> "Services":
        return cls(
            books=BookService(),
            issues=IssueService(today_fn),
            copies=CopyService(),
            stats=StatsService(today_fn),
            settings=SettingsService(),
        )
