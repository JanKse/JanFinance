import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession


def test_only_local_addresses_are_served(api):
    assert api.get("/api/accounts", headers={"host": "evil.example"}).status_code == 400
    assert api.get("/api/accounts", headers={"host": "127.0.0.1:8010"}).status_code == 200


def test_changes_from_other_sites_are_rejected(api):
    for site, status in (("cross-site", 403), ("same-site", 403), ("same-origin", 409)):
        headers = {"sec-fetch-site": site}
        assert api.post("/api/investments/refresh", headers=headers).status_code == status
    assert api.get("/health", headers={"sec-fetch-site": "cross-site"}).status_code == 200


def test_database_errors_do_not_contain_values(api, add_account):
    account = add_account()

    async def rename():
        async with AsyncSession(api.app.state.engine) as session:
            await session.execute(text("ALTER TABLE transactions RENAME COLUMN note TO other"))
            await session.commit()

    api.portal.call(rename)
    body = {"date": "2026-02-01", "type": "prijem", "amount": 7654321, "account_id": account}
    # The server logs this error with its message.
    with pytest.raises(OperationalError) as error:
        api.post("/api/transactions", json={**body, "note": "tajna"})
    assert "7654321" not in str(error.value) and "tajna" not in str(error.value)
