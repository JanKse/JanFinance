"""Bank statements: text of a PDF, and which of its transactions the app does not have yet."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date as Date
from pathlib import Path
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.dates import next_date

MAX_FILE_SIZE = 20 * 1024 * 1024
PAGES_AT_ONCE = 10

# The bank books a card payment a few days later than it was made.
DAYS_APART = 5

# A recurring payment in a foreign currency costs a bit more or less every month.
SIMILAR = 0.1


def read_pdf(path: str, first_page: int) -> dict[str, Any]:
    file = Path(path.strip().strip('"')).expanduser()
    if file.suffix.lower() != ".pdf":
        raise ToolError("Výpis musí byť súbor PDF.")
    if not file.is_absolute():
        raise ToolError("Zadaj celú cestu k súboru, napríklad C:\\Users\\meno\\Downloads\\v.pdf.")
    try:
        if file.stat().st_size > MAX_FILE_SIZE:
            raise ToolError("Súbor je väčší ako 20 MB.")
        reader = PdfReader(file)
        # Files without a password for opening are decrypted on their own.
        count = len(reader.pages)
        if first_page > count:
            raise ToolError(f"Výpis má len {count} strán.")
        last_page = min(first_page + PAGES_AT_ONCE - 1, count)
        texts = {
            number: reader.pages[number - 1].extract_text(extraction_mode="layout")
            for number in range(first_page, last_page + 1)
        }
    except OSError as error:
        raise ToolError(f"Súbor sa nedá otvoriť: {file}") from error
    except PyPdfError as error:
        raise ToolError("PDF sa nedá prečítať. Je poškodené alebo chránené heslom.") from error
    if not any(text.strip() for text in texts.values()):
        raise ToolError("Na týchto stranách nie je text, výpis je asi naskenovaný obrázok.")
    return {
        "page_count": count,
        "next_page": last_page + 1 if last_page < count else None,
        "pages": [{"page": number, "text": text} for number, text in texts.items()],
    }


@dataclass(frozen=True)
class Movement:
    """A change of the account balance in cents."""

    date: Date
    change: int
    label: str


def recorded_movement(transaction: dict[str, Any], account_id: int) -> Movement:
    """How a transaction in the app changed the balance of the account."""
    amount = transaction["amount"]
    if transaction["to_account_id"] == account_id:
        change = transaction["to_amount"] or amount
    else:
        change = amount if transaction["type"] == "prijem" else -amount
    label = transaction["note"] or transaction["category"] or transaction["type"]
    return Movement(Date.fromisoformat(transaction["date"]), change, label)


def unconfirmed_payments(
    subscriptions: Iterable[dict[str, Any]], account_id: int, until: Date
) -> list[Movement]:
    """Recurring payments of the account the app still offers to confirm."""
    result = []
    for row in subscriptions:
        if not row["active"] or row["account_id"] != account_id:
            continue
        change = row["amount"] if row["type"] == "prijem" else -row["amount"]
        due = Date.fromisoformat(row["next_due"])
        while due <= until:
            result.append(Movement(due, change, row["name"]))
            due = next_date(due, row["due_day"])
    return result


def match(rows: dict[int, Movement], known: list[Movement]) -> dict[int, Movement]:
    """Pairs rows of a statement with known movements of the same amount, each used only once.

    The same day goes first, so that a repeated import finds exactly the rows it has written.
    """
    left = list(known)
    pairs: dict[int, Movement] = {}
    for days in range(DAYS_APART + 1):
        for number, row in rows.items():
            if number in pairs:
                continue
            for other in left:
                if other.change == row.change and abs((other.date - row.date).days) == days:
                    pairs[number] = other
                    left.remove(other)
                    break
    return pairs


def unpaired(known: list[Movement], pairs: dict[int, Movement]) -> list[Movement]:
    left = list(known)
    for other in pairs.values():
        left.remove(other)
    return left


def similar(row: Movement, payments: list[Movement]) -> Movement | None:
    """The recurring payment closest in amount to the row, if it can be the same one."""
    candidates = [
        other
        for other in payments
        if other.change * row.change > 0
        and abs((other.date - row.date).days) <= DAYS_APART
        and abs(other.change - row.change) <= SIMILAR * abs(other.change)
    ]
    return min(candidates, key=lambda other: abs(other.change - row.change), default=None)
