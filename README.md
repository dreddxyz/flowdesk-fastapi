# Flowdesk

A small admissions dashboard for an online school, built with Python, FastAPI and SQLite.

[Open the dashboard](https://flowdesk-fastapi.pages.dev/) · [Try the API](https://flowdesk-fastapi.pages.dev/docs) · [Как это работает на русском](docs/fastapi.md) · [Mobile screenshot](docs/mobile.jpg)

![The admissions desk with three courses, seat counts and applications](docs/dashboard.jpg)

## Fill the last seat and try the waitlist

1. Open application **1042**. The Python course has one free seat.
2. Select **Зачислена** and click **Сохранить**. Reload the page. Five seats are now taken.
3. Open **1039**. Direct enrollment is disabled. Select **В очереди** and save. Repeat for **1024** using the search box, then clear the search.
4. Open **Очередь**. The two applicants are listed in the order they joined the queue, even though **1024** applied earlier.
5. Go back to **Все**, open **1042**, select **Отказ** and save. **1039** gets the seat automatically, **1024** moves to first place and the course stays full.
6. Choose **Демо-режим → Сбросить изменения** to start over.

![Python has five occupied seats and two people waiting in order](docs/waitlist.jpg)

You can also filter by status, course and source, find a name or number, view enrolled students under **Группы**, and download the filtered rows as CSV.

## Local development

The project uses Python 3.13 or 3.14. A checkout with [uv](https://docs.astral.sh/uv/) needs two commands.

```sh
uv sync --frozen
uv run python -m uvicorn src.local:app --host 127.0.0.1 --port 8085 --reload
```

Open [the dashboard](http://127.0.0.1:8085/) or [Swagger UI](http://127.0.0.1:8085/docs). The local database is created on first launch. The frontend has no build step.

If you already have the prepared virtual environment on Windows, run this from the project folder.

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.local:app --port 8085 --reload
```

## How requests work

| Request | Purpose |
| --- | --- |
| `GET /api/board` | Read the courses and applications for one workspace |
| `PATCH /api/applications/{id}` | Change a status, e.g. `{"status":"enrolled"}` or `{"status":"waitlisted"}` |
| `POST /api/reset` | Remove the current workspace's edits |

Each request carries the same random UUIDv4 in the `X-Workspace` header. The browser stores that ID locally. [FastAPI](src/api.py) validates input and returns a fresh snapshot. [The roster](src/admissions.py) checks capacity and maintains a separate queue for each course.

- A full course accepts new waitlist entries. Direct enrollment returns HTTP 409. Joining again preserves the original position. Leaving and rejoining puts the applicant last.
- Each application includes a one-based `waitlist_position` or `null`. If a change promotes someone, the PATCH response includes their ID in `X-Promoted-Id`.
- [SQLite](src/storage.py) saves the released seat and the promotion together, only if the stored snapshot still matches the one we read. A concurrent change triggers a fresh capacity and queue check. Two identical cancellations can only promote one person.

This is a teaching demo with 20 fictional applications. Workspace IDs separate browsers and provide no authentication. Edits expire 24 hours after the last change. The demo uses a single SQLite-backed Durable Object in production. Real student records would need authentication, access control and a different retention policy.

## Tests

Run the Python tests and frontend unit tests from the project root. Node.js 22+ is required for JavaScript tests. The browser suite also needs pnpm, Chrome or Edge, and the running local server.

```sh
uv run python -m pytest -q
node --test tests/model.test.js
pnpm install --frozen-lockfile
node --test tests/ui.browser.js
```

With the server running, `uv run python examples/last_seat.py` prints **200, 200, 409**. To verify a deployed instance, use `uv run python tests/check_deployment.py https://flowdesk-fastapi.pages.dev`. Both scripts use fresh workspaces and reset their changes.

## Hosting

Cloudflare Pages serves the files in [public](public). A [service binding](pages/wrangler.jsonc) forwards API and documentation requests to a [Python Worker](src/worker.py). The same FastAPI routes run on Uvicorn locally. The Worker has no public workers.dev URL.

To deploy your own copy, choose unique Worker and Pages names in both Wrangler configs. Create your Pages project with `main` as its production branch. From an authenticated checkout with the dependencies installed, run

```sh
uv run pywrangler sync
pnpm exec wrangler deploy
cd pages
pnpm exec wrangler pages deploy --branch main
```
