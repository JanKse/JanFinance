# JanFinance

Sledovanie osobných financií: účty v EUR a CZK, sporiace účty s úrokom, predplatné, náklady na auto, ciele, projekcia a prehľad v eurách.

## Spustenie

Treba [uv](https://docs.astral.sh/uv/) a Node.js. Backend a frontend bežia každý vo vlastnom termináli.

```powershell
cd backend
uv sync
uv run uvicorn app.main:app --port 8010 --reload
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

## Testy

```powershell
cd backend
uv run pytest
```

```powershell
cd frontend
npm test
npm run build
```
