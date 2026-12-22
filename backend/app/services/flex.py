"""IBKR Flex Web Service: downloads a statement prepared by a saved Flex Query.

The token can only read reports, it cannot trade or move money. It is part of the request URL,
so URLs must never be logged or included in an error.
"""

import asyncio
import logging
from collections.abc import Iterable
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import Request as HttpRequest
from urllib.request import urlopen
from xml.etree import ElementTree
from xml.etree.ElementTree import Element

from pydantic import BaseModel, ValidationError

from app.errors import UnavailableError
from app.schemas.flex import FlexCash, FlexPeriod, FlexPosition, FlexStatement, FlexValue

URL = "https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService/"

# Generating a statement takes a while. IBKR allows 10 requests a minute.
# The limit of urlopen is for every read, a slow response could take much longer.
TIMEOUT = 60
DELAYS = (3, 5, 10, 15, 20, 20)
TRY_AGAIN = {"1001", "1004", "1005", "1006", "1007", "1008", "1009", "1018", "1019", "1021"}

MESSAGES = {
    "1010": "Tento typ Flex Query už IBKR nepodporuje, vytvor Activity Flex Query.",
    "1011": "Flex Web Service je v IBKR vypnutá.",
    "1012": "Platnosť tokenu IBKR vypršala, vygeneruj nový.",
    "1013": "Token IBKR je obmedzený na inú IP adresu.",
    "1014": "Query ID pre IBKR nie je platné.",
    "1015": "Token IBKR nie je platný.",
}


logger = logging.getLogger(__name__)


class FlexError(UnavailableError):
    def __init__(self, code: str):
        self.code = code
        default = "IBKR výpis teraz nevie pripraviť, skús to neskôr."
        if code not in TRY_AGAIN:
            default = "IBKR výpis odmietlo."
        super().__init__(f"{MESSAGES.get(code, default)} (kód {code})")


def fetch(method: str, token: str, query: str) -> bytes:
    url = f"{URL}{method}?{urlencode({'t': token, 'q': query, 'v': 3})}"
    with urlopen(HttpRequest(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as response:
        return response.read()


async def call(method: str, token: str, query: str) -> Element:
    try:
        root = ElementTree.fromstring(
            await asyncio.wait_for(asyncio.to_thread(fetch, method, token, query), TIMEOUT)
        )
    except (OSError, HTTPException, ElementTree.ParseError, LookupError, ValueError) as error:
        logger.warning("IBKR %s failed: %s", method, type(error).__name__)
        raise UnavailableError("IBKR sa nepodarilo načítať, skús to neskôr.") from error
    if code := root.findtext("ErrorCode"):
        raise FlexError(code.strip())
    return root


async def download(token: str, query_id: str) -> FlexStatement:
    delays = iter(DELAYS)
    reference = None
    while reference is None:
        try:
            root = await call("SendRequest", token, query_id)
            reference = root.findtext("ReferenceCode")
        except FlexError as error:
            if error.code not in TRY_AGAIN or (delay := next(delays, None)) is None:
                raise
            logger.info("IBKR cannot prepare the statement yet (code %s)", error.code)
            await asyncio.sleep(delay)
        else:
            if not reference:
                raise UnavailableError("IBKR poslalo neočakávanú odpoveď.")
    lost = False
    for delay in delays:
        await asyncio.sleep(delay)
        try:
            root = await call("GetStatement", token, reference.strip())
        except FlexError as error:
            if error.code not in TRY_AGAIN:
                raise
            logger.info("IBKR statement is not ready yet (code %s)", error.code)
        except UnavailableError:
            # A single lost connection does not matter, the statement is still being prepared.
            if lost:
                raise
            lost = True
        else:
            return parse(root)
    raise UnavailableError("IBKR pripravuje výpis príliš dlho, skús to neskôr.")


def read[T: BaseModel](model: type[T], section: str, rows: Iterable[Element]) -> list[T]:
    try:
        return [
            model.model_validate({key: value for key, value in row.items() if value.strip()})
            for row in rows
        ]
    except ValidationError as error:
        fields = ", ".join(sorted({str(item["loc"][0]) for item in error.errors()}))
        raise UnavailableError(
            f"Vo výpise z IBKR chýbajú alebo majú zlý formát polia: {fields} (sekcia {section})."
        ) from None


def parse(root: Element) -> FlexStatement:
    statements = root.findall("FlexStatements/FlexStatement")
    if len(statements) != 1:
        raise UnavailableError("Flex Query musí obsahovať práve jeden účet IBKR.")
    [period] = read(FlexPeriod, "FlexStatement", statements)
    values = read(
        FlexValue,
        "Net Asset Value (NAV) in Base",
        statements[0].iterfind("EquitySummaryInBase/EquitySummaryByReportDateInBase"),
    )
    if not values:
        raise UnavailableError("Vo Flex Query chýba sekcia Net Asset Value (NAV) in Base.")
    if statements[0].find("OpenPositions") is None:
        raise UnavailableError("Vo Flex Query chýba sekcia Open Positions.")
    positions = read(
        FlexPosition, "Open Positions", statements[0].iterfind("OpenPositions/OpenPosition")
    )
    # With both levels selected, every lot is also included in its summary row.
    lots = [row for row in positions if row.levelOfDetail.upper() == "LOT"]
    summaries = [row for row in positions if row.levelOfDetail.upper() == "SUMMARY"]
    return FlexStatement(
        from_date=period.fromDate,
        values=values,
        positions=summaries or positions,
        lots=lots,
        deposits=parse_deposits(statements[0]),
    )


def parse_deposits(statement: Element) -> list[FlexCash] | None:
    section = statement.find("CashTransactions")
    if section is None:
        return None
    if any("type" not in row.attrib for row in section):
        raise UnavailableError("Vo výpise z IBKR chýba pole Type (sekcia Cash Transactions).")
    # The section can also contain dividends, interest and fees, which belong to the return.
    rows = [
        row
        for row in section.iterfind("CashTransaction")
        if row.get("type", "").startswith("Deposits")
    ]
    deposits = read(FlexCash, "Cash Transactions", rows)
    # With both levels selected, every transaction is also included in its summary row.
    details = [row for row in deposits if row.levelOfDetail.upper() != "SUMMARY"]
    return details or deposits
