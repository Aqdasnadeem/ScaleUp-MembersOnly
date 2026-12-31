# Scale Up

Scale Up is a student business analytics frontend for uploading sales, inventory, expenses, and customer-review CSVs to its FastAPI service.

## Run locally

Requirements: Node.js 20.9 or later and the FastAPI service reachable at `http://localhost:8000`.

1. Install dependencies:
   ```powershell
   npm.cmd install
   ```
2. Set `NEXT_PUBLIC_API_URL` in `.env.local` to the FastAPI origin. For local development, use `http://localhost:8000`.
3. Start the website:
   ```powershell
   npm.cmd run dev
   ```
4. Open [http://localhost:3000](http://localhost:3000).

Sign-up, sign-in, business lookup, CSV preview/upload, templates, upload history, and authenticated dashboard sales analytics call FastAPI directly. The dashboard's gross revenue, distinct orders, average order value, and daily/monthly trend come from `GET /analytics/sales` and can be filtered by inclusive dates. Public `/demo` pages use sample data and are separate from authenticated application pages. Password recovery is not part of the current FastAPI contract.

The product ranking table uses `GET /analytics/products` and compares the selected dates
with the immediately preceding equal-length period. Sort by product, revenue, previous
revenue, or margin; unavailable margins appear as N/A. Margins use the current stored
product cost, so they are not historical cost estimates.

The Inventory and Alerts pages use the authenticated FastAPI inventory alerts endpoint.
Alerts link to product details and use each product's latest uploaded inventory snapshot;
the business's configured low-stock threshold determines low stock.
Inventory products link to a chart of their recorded stock snapshots from the authenticated
history API. The chart shows saved stock levels, not transactions inferred between snapshots.
Inventory filters include in-stock products; the Alerts page filters low-stock and stockout
items. Product rankings can be searched by name or code and filtered by margin availability.

The Expenses page uses the authenticated local expense analytics API to compare
category totals with the preceding calendar month and expand individual entries.
When the previous total is zero, the percentage change is shown as N/A.

The Anomalies page filters the local authenticated anomaly API by type and expands
each finding into a chart of its actual evidence. Local on-demand rules are provisional
and distinct from the pending P2-29 scheduled anomaly job.

The Ask the assistant page calls the authenticated `/agent/questions` and
`/agent/history` backend endpoints. It displays the answer, tool steps, evidence,
and the latest 50 questions for the signed-in user. The backend requires its
agent history migration and a locally running Ollama model; see its README.
Feedback semantic search is not yet an agent tool.
Assistant answers support Markdown and show tool steps and supporting records in collapsible
sections without displaying internal identifiers.

The Feedback insights page is a design preview only. Sentiment counts, topics and
feedback rows remain unavailable until the P2-31/P2-32 backend is connected.

## Checks

```powershell
npm.cmd run lint
npm.cmd test
npm.cmd run build
```

`npm run lint` checks application, script, and video source files. Tests cover password rules, date/profile validation, CSV validation, password hashing, and the four assistant question handlers.

The database-backed signup/sign-in/logout, row-level isolation, reset-token, and profile-persistence tests run when `TEST_DATABASE_URL` points to a dedicated disposable database with migrations applied. Otherwise they are skipped. To migrate the test database in PowerShell, temporarily set `$env:DATABASE_URL = $env:TEST_DATABASE_URL`, run `npm.cmd run db:migrate`, then run `npm.cmd test`. Do not point it at production data.

## Walkthrough video

The Remotion source is in `video/`. Render the 40-second, 1920x1080, 30 fps walkthrough and its player assets with:

```powershell
npm.cmd run video:render
```

The command writes an MP4, a WebM, and a poster to `public/video/`. Captions are maintained separately in `public/video/walkthrough.en.vtt`; the video has no audio. The first render may download Remotion's Chromium renderer.

## Feature status

- **Implemented:** FastAPI sign-up/sign-in, token-protected application pages, CSV preview/mapping/upload, upload-job polling, upload history, and live sales KPIs/trends on the dashboard.
- **Demo:** public sample data and sample assistant pages.
- **Planned:** downloadable PDF reports and a standalone forecasting page.

History lists upload jobs from FastAPI. Password recovery is not available in the current FastAPI contract.
