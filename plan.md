# PerpDex Frontend Container Plan

## Context
The project is a Docker-based Python backend that ingests and serves perpetual DEX funding rates
from multiple exchanges (Hyperliquid, Paradex, Extended/X10, EdgeX, Nado, Variational) via a
FastAPI on port 8000. There is currently no frontend. This plan adds a standalone frontend
container that consumes the existing REST API to visualise funding rates.

---

## Tech Stack Decision
- **React + Vite** (lightweight, fast build, good ecosystem)
- **TanStack Query** (`@tanstack/react-query`) – data fetching, caching, auto-refresh
- **TanStack Table** (`@tanstack/react-table`) – headless table for the funding rate pivot
- **Tailwind CSS** (utility-first, no extra CSS overhead)
- **Recharts** (simple, declarative charts for historical graphs)
- **Docker**: `Dockerfile.frontend` + Nginx to serve the built static files
- Port: **3001** (3000 is already used by dbgate)

---

## Steps

### Phase 1 – Bootstrap
- [x] 1.1 Create `frontend/` directory with Vite + React scaffold (`package.json`, `vite.config.js`, `index.html`, `src/`)
- [x] 1.2 Add Tailwind CSS configuration
- [x] 1.3 Write `Dockerfile.frontend` (multi-stage: `node:20-alpine` build → `nginx:alpine` serve)
- [x] 1.4 Add `frontend` service to `docker-compose.yml` on port **3001**, depending on `api`
- [x] 1.5 Verify container starts and serves blank page

### Phase 2 – Funding Rate Table (core view)
- [x] 2.1 `src/api.js` – thin fetch wrapper for the 4 backend endpoints:
  - `GET /exchanges`
  - `GET /funding/latest` (no filters → all exchanges + symbols)
  - `GET /funding/history`
  - `GET /instruments`
- [x] 2.2 `src/hooks/useFundingRates.js` – TanStack Query `useQuery` that refetches `/funding/latest` every 30 s (automatic background refresh)
- [x] 2.3 `src/components/FundingTable.jsx` – TanStack Table headless pivot table:
  - **Columns** = exchanges (from `/exchanges`)
  - **Rows** = normalized symbols (union across all exchanges)
  - Cells show `funding_rate`; empty cell if exchange has no data for that symbol
- [x] 2.4 Show "last updated" timestamp and loading/error states
- [x] 2.5 Manual refresh button

### Phase 3 – Colour Coding
- [x] 3.1 Negative funding rate → red background/text on cell
- [x] 3.2 Positive funding rate → green background/text on cell
- [x] 3.3 Zero / null → neutral (grey)
- [x] 3.4 Intensity scales with magnitude (darker = more extreme)

### Phase 3.5 – Funding Timeframe Normalization
- [x] 3.5.1 Normalize stored funding rates to a common 1-hour basis in the backend
- [x] 3.5.2 Persist original funding rate and source interval metadata in the database
- [x] 3.5.3 Expose normalized funding data through the existing REST endpoints

### Phase 4 – Symbol Filter
- [x] 4.1 Search/filter input above table (case-insensitive substring match on symbol)
- [x] 4.2 Filter state stored in URL query param `?symbol=BTC` for shareability
- [x] 4.3 "Clear filter" button

### Phase 5 – Exchange Selector
- [x] 5.1 Checkbox group listing all active exchanges (fetched from `/exchanges`)
- [x] 5.2 Toggle individual exchanges to show/hide their columns
- [x] 5.3 "Select all / Deselect all" shortcut
- [x] 5.4 Persist selection in `localStorage`

### Phase 6 – Historical Funding Graph
- [x] 6.1 Clicking a cell (or a symbol row header) opens a drawer/modal
- [x] 6.2 Fetch `/funding/history?symbol={sym}&limit=500` (optionally `&exchange={ex}`)
- [x] 6.3 Line chart (Recharts `<LineChart>`) – one line per exchange
- [ ] 6.4 Toggle: "All exchanges combined" vs "Per exchange" (separate series)
- [x] 6.5 X-axis = time, Y-axis = funding rate %, tooltip on hover
- [x] 6.6 Close drawer returns to main table

### Phase 7 – Bonus / Nice-to-have (prioritise as desired)
- [ ] 7.1 **Arbitrage highlight**: for each symbol row compute `max(rate) - min(rate)` across all exchanges; if the spread exceeds a configurable threshold (e.g. 0.01%), highlight the row — indicates a potential cross-exchange funding arbitrage regardless of sign
- [x] 7.2 **Sort**: click column header to sort rows by that exchange's rate (asc/desc)
- [x] 7.3 **Auto-refresh indicator**: countdown timer showing time until next poll
- [ ] 7.4 **Stats row**: min/max/avg funding rate across exchanges per symbol
- [ ] 7.5 **Export CSV**: download current table as CSV
- [ ] 7.6 **Dark mode**: toggle via Tailwind `dark:` classes
- [x] 7.7 **Mobile responsive**: collapsible exchange columns on small screens
- [x] 7.8 **Timeframe selector**: switch between `1h`, `4h`, `8h`, `1d`, and `APY` views

### Phase 8 – Quality Guardrails
- [x] 8.1 Add reusable funding-table helpers for normalization and cell formatting
- [x] 8.2 Add frontend unit tests for normalization, filtering, and funding colour behaviour
- [ ] 8.3 Add interaction-level tests for the table/drawer flow

---

## Critical Files to Create / Modify
| Action | Path |
|--------|------|
| Create | `frontend/` (entire directory) |
| Create | `frontend/package.json` |
| Create | `frontend/vite.config.js` |
| Create | `frontend/index.html` |
| Create | `frontend/src/main.jsx` |
| Create | `frontend/src/api.js` |
| Create | `frontend/src/hooks/useFundingRates.js` (TanStack Query) |
| Create | `frontend/src/components/FundingTable.jsx` |
| Create | `frontend/src/components/HistoryDrawer.jsx` |
| Create | `Dockerfile.frontend` |
| Modify | `docker-compose.yml` (add `frontend` service) |

## Existing Backend Endpoints (no changes needed)
- `GET /exchanges` → `src/perpdex/api/main.py`
- `GET /funding/latest` → `src/perpdex/api/main.py`
- `GET /funding/history` → `src/perpdex/api/main.py`

---

## Verification
1. `docker compose up frontend --build` → container starts, `http://localhost:3001` loads
2. Table renders with real exchange columns and symbol rows
3. Cells show red/green colouring
4. Symbol filter narrows rows in real time
5. Exchange checkboxes hide/show columns
6. Clicking a symbol opens history drawer with line chart
7. `docker compose up` (full stack) → all services healthy
8. `cd frontend && npm test && npm run build` → unit tests and production bundle succeed
