# JanFinance

Sledovanie osobných financií: účty v EUR a CZK, sporiace účty s úrokom, predplatné, náklady na auto, ciele, projekcia a prehľad v eurách.

## Spustenie

Treba [uv](https://docs.astral.sh/uv/) a Node.js. Backend a frontend bežia každý vo vlastnom termináli.

```powershell
cd backend
uv sync
uv run python main.py
```

```powershell
cd frontend
npm install
npm run dev
```

Aplikácia je potom na <http://localhost:5173>, popis API na <http://localhost:8010/docs>.

## Dáta

Všetko je v súbore `backend/janfinance.db`, ktorý sa do gitu neukladá. Zálohuj ho skopírovaním pri vypnutom backende. Iné miesto nastaví premenná `JANFINANCE_DB`.

Aplikácia nemá prihlasovanie, preto má bežať len na tomto počítači. Von sa pýta jedine na kurz EUR/CZK (Frankfurter API, kurz ECB).

## Štruktúra backendu

- `app/routers`: endpointy API
- `app/schemas`: vstupy a výstupy API v Pydanticu
- `app/services`: výpočty a pravidlá (úroky, ciele, projekcia, kurz)
- `app/repositories`: dopyty do databázy
- `app/models`: tabuľky v SQLAlchemy
- `alembic`: migrácie databázy

Migrácie sa pri štarte backendu spustia samy. Po zmene tabuliek vytvor novú v priečinku `backend`:

```powershell
uv run alembic revision --autogenerate -m "short description"
```

## Testy a kontroly

```powershell
cd backend
uv run pytest
uv run ruff format
uv run ruff check
uv run ty check
```

```powershell
cd frontend
npm test
npm run build
```
