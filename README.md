# JanFinance

Sledovanie osobných financií: účty v EUR a CZK, sporiace účty s úrokom, predplatné, náklady na auto, ciele, investície z IBKR, projekcia a prehľad v eurách.

## Spustenie pri vývoji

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

Aplikácia je potom na <http://localhost:5173>, popis API na <http://localhost:8010/docs> (iba pri vývoji, stránka načítava skript z cdn.jsdelivr.net).

## Nasadenie v Dockeri (WSL)

Celá aplikácia je jeden kontajner. V Ubuntu vo WSL:

```bash
cd /mnt/c/Project/JanFinance
docker compose up -d --build
```

Beží na <http://localhost:8020>. Iný port nastaví premenná `JANFINANCE_PORT`. Rovnaký príkaz nasadí aj novú verziu. Kontajner sa po reštarte Dockeru spustí sám a pripojiť sa k nemu dá len z tohto počítača.

Databáza je vo volume `janfinance-data`, oddelená od vývojovej databázy `backend/janfinance.db`. Príkaz `docker compose down -v` ju zmaže, bez `-v` ostane.

Prenesenie vývojovej databázy do Dockeru, pri vypnutom vývojovom backende. Prepíše dáta v Dockeri:

```bash
docker compose build
docker compose stop
docker compose run --rm app python -m app.copy_db /data/janfinance.db /data/pred-obnovou.db
docker compose run --rm -v ./backend:/import app python -m app.copy_db /import/janfinance.db /data/janfinance.db
docker compose up -d
```

Druhý `run` potrebuje, aby priečinok `backend` mohol čítať aj iný používateľ, vo WSL na `/mnt/c` to platí. Pôvodné dáta ostanú vo volume v súbore `pred-obnovou.db`. Pri prvom nasadení, keď vo volume ešte databáza nie je, prvý `run` vynechaj.

Záloha:

```bash
docker compose exec app python -m app.copy_db /data/janfinance.db /tmp/zaloha.db
docker compose cp app:/tmp/zaloha.db ./janfinance-zaloha.db
```

Aplikácia pri tom môže bežať. Samotný súbor databázy nekopíruj, posledné zmeny môžu byť ešte v žurnále vedľa neho.

Obnovenie zo zálohy, prepíše dáta v Dockeri a pôvodné odloží do `/data/pred-obnovou.db`:

```bash
docker compose stop
docker compose run --rm app python -m app.copy_db /data/janfinance.db /data/pred-obnovou.db
docker compose run --rm -v .:/import app python -m app.copy_db /import/janfinance-zaloha.db /data/janfinance.db
docker compose up -d
```

Token IBKR sa číta z `backend/.env`, do obrazu sa nekopíruje. Po jeho zmene spusti znova `docker compose up -d`.

## Dáta

Pri vývoji je všetko v súbore `backend/janfinance.db`, ktorý sa do gitu neukladá. Zálohuj ho príkazom `uv run python -m app.copy_db janfinance.db zaloha.db` v priečinku `backend`. Iné miesto nastaví premenná `JANFINANCE_DB`.

Aplikácia nemá prihlasovanie, preto má bežať len na tomto počítači. Odpovedá iba na adresách `localhost` a `127.0.0.1`. Von sa pýta jedine na kurzy mien (Frankfurter API, kurzy ECB) a na výpis z IBKR, ak ho nastavíš.

## Investície z IBKR

Aplikácia si raz denne stiahne pozície a hodnotu portfólia cez IBKR Flex Web Service. Token vie výpisy iba čítať, nedá sa ním obchodovať ani presúvať peniaze.

1. V IBKR Client Portal otvor Performance & Reports, potom Flex Queries.
2. Vytvor Activity Flex Query pre jeden účet so sekciami:
   - Net Asset Value (NAV) in Base: Currency, Report Date, Cash, Total
   - Open Positions (úrovne Summary aj Lot): Symbol, Description, Asset Class, Conid, ISIN, Currency, FX Rate to Base, Quantity, Mark Price, Position Value, Cost Basis Money, FIFO Unrealized P/L, Open Price, Open Date Time, Level of Detail
   - Cash Transactions (nepovinná): typ Deposits & Withdrawals, polia Currency, FX Rate to Base, Report Date, Type, Amount, Level of Detail. Z nej sa počíta výnos očistený od vkladov. Akcie presunuté od iného brokera v nej nie sú, výnos ich zaráta ako zisk.
3. Nastav formát XML, obdobie Last 365 Calendar Days (z neho vznikne história) a dátum yyyyMMdd. Ulož a zapíš si Query ID.
4. Vo Flex Web Service Configuration službu zapni a vygeneruj token. Predvolene platí len 6 hodín, vyber najdlhšiu platnosť.
5. Skopíruj `backend/.env.example` do `backend/.env` a doplň token a Query ID. Súbor `.env` sa do gitu neukladá a token nikomu neposielaj.

Z úrovne Lot vzniknú jednotlivé nákupy a slovenský časový test: akcie a ETF z regulovaného trhu sú pri predaji oslobodené po roku od nadobudnutia (§ 9 ods. 1 písm. k) zákona 595/2003). Ráta sa od dátumu obchodu. Zákon zároveň žiada, aby bol cenný papier prijatý na trh viac ako rok, to aplikácia nevie overiť. Na opcie sa test nevzťahuje.

Názvy v IBKR sa môžu mierne líšiť. Ak vo výpise niečo chýba, aplikácia napíše, ktoré pole alebo sekcia to je.

## Claude (MCP server)

Claude vie cez MCP server čítať dáta z aplikácie, zapísať výdavok a importovať bankový výpis v PDF. Server je malý program, ktorý si Claude spustí sám na tomto počítači a ktorý volá API bežiacej aplikácie. Funguje v Claude Code a v Claude Desktop na tomto počítači, v mobile a na webe claude.ai nie. Nič nové sa do siete neotvára.

Čo si Claude cez server prečíta, vrátane textu výpisu, sa spracuje v službe Claude, teda mimo tohto počítača.

Claude Code:

```powershell
claude mcp add --scope user janfinance -- uv run --directory C:/Project/JanFinance/backend python -m janfinance_mcp
```

Claude Desktop, súbor `claude_desktop_config.json` (Settings, Developer, Edit Config). Ak `uv` nenájde, zadaj celú cestu k `uv.exe`:

```json
{
  "mcpServers": {
    "janfinance": {
      "command": "uv",
      "args": ["run", "--directory", "C:/Project/JanFinance/backend", "python", "-m", "janfinance_mcp"]
    }
  }
}
```

Server sa pripája na aplikáciu v Dockeri, <http://127.0.0.1:8020>. Inú adresu, napríklad vývojový backend, nastaví premenná `JANFINANCE_URL`.

Import výpisu: povedz Claude cestu k PDF a účet. Claude prečíta text, ukáže náhľad a zapíše ho až po tvojom súhlase.

- Súčet pohybov musí sedieť so zostatkami na výpise, inak sa nič nezapíše.
- Pohyb s rovnakou sumou, ktorý už je v aplikácii najviac 5 dní vedľa, sa preskočí. Preskočia sa aj opakované platby, ktoré čakajú na potvrdenie v aplikácii.
- Opakovanú platbu s podobnou sumou (rozdiel do 10 %, napríklad platba v cudzej mene) náhľad iba označí. Či ju zapísať, rozhodneš ty.
- Preskočený riadok sa dá zapísať, keď o to Claude požiadaš.
- Výpis chránený heslom ani naskenovaný výpis prečítať nevie.

Výpisy neukladaj do priečinka projektu, repozitár je verejný.

## Logy

Backend píše logy do terminálu, v ktorom beží. V Dockeri ich ukáže:

```bash
docker compose logs -f --tail 100
```

Je v nich čas, každá požiadavka, odmietnuté a zlyhané požiadavky, migrácie a sťahovanie kurzov a investícií. Token IBKR ani sumy sa nelogujú. Docker drží najviac 30 MB logov.

Podrobnosť nastaví premenná `JANFINANCE_LOG_LEVEL`, predvolene `INFO`. S hodnotou `WARNING` ostanú z aplikácie iba problémy.

## Štruktúra backendu

- `app/routers`: endpointy API
- `app/schemas`: vstupy a výstupy API v Pydanticu
- `app/services`: výpočty a pravidlá (úroky, ciele, projekcia, kurzy, IBKR)
- `app/repositories`: dopyty do databázy
- `app/models`: tabuľky v SQLAlchemy
- `alembic`: migrácie databázy
- `janfinance_mcp`: MCP server pre Claude, nie je súčasťou obrazu pre Docker

Migrácie sa pri štarte backendu spustia samy. Predtým sa databáza skopíruje vedľa seba do súboru `janfinance-pred-migraciou-<verzia>.db`. Keď migrácia zlyhá, databáza ostane nezmenená. Po zmene tabuliek vytvor novú v priečinku `backend`:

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

## Ďalší vývoj

Plánované a voliteľné funkcie sú v [ROADMAP.md](ROADMAP.md).
