# 📚 Book Tracker

A minimal Flask + Jinja + SQLite web app for managing a personal book
library and tracking a daily reading streak. Solo-project MVP — no JS
framework, no build step, just Flask rendering server-side templates.

---

## Features

- **Full CRUD on books** — add, view, edit, and delete books (title,
  author, price, category).
- **Daily reading streak** — a one-click "log today's reading" check-in,
  with current-streak and longest-streak calculation.
- **Dashboard** — streak stats, a 30-day activity chart, and a
  books-by-category breakdown, both rendered with Chart.js.
- **Bootstrap styling** with a small decorative Three.js particle
  background on the home page (purely cosmetic, safe to remove).

---

## Tech Stack

| Layer     | Choice                          |
|-----------|----------------------------------|
| Backend   | Flask (Python)                   |
| Templates | Jinja2                            |
| Database  | SQLite (`sqlite3`, no ORM)       |
| Styling   | Bootstrap 5 (CDN)                 |
| Charts    | Chart.js (CDN)                    |
| Extras    | Three.js (CDN, decorative only)  |

No JavaScript build tooling, no npm install — everything is pulled from
CDN links in the templates.

---

## Project Structure

```
book_tracker/
├── app.py                  # All routes, DB setup, streak logic
├── storage/
│   └── db.sqlite           # Created automatically on first run
└── templates/
    ├── home.html            # Library list + edit/delete/add + check-in
    ├── add_books.html        # Add-book form
    ├── edit_book.html        # Edit-book form
    ├── details.html          # Single book detail view
    └── dashboard.html        # Streaks + Chart.js analytics
```

---

## Setup & Run

```bash
# 1. Install Flask
pip install flask

# 2. Run the app
python app.py

# 3. Open in your browser
http://127.0.0.1:5000
```

`storage/db.sqlite` and its tables are created automatically the first
time the app starts — no manual migration step needed.

---

## Routes

| Method    | Path                     | Purpose                              | Template          |
|-----------|--------------------------|---------------------------------------|--------------------|
| GET       | `/`                      | List all books                        | `home.html`        |
| GET/POST  | `/books/add/`            | Add-book form / create a book         | `add_books.html`   |
| GET/POST  | `/books/edit/<id>/`      | Edit-book form / update a book        | `edit_book.html`   |
| POST      | `/books/delete/<id>/`    | Delete a book                         | — (redirects to `/`) |
| GET       | `/books/<id>/`           | View a single book's details          | `details.html`     |
| GET       | `/books/dashboard/`      | View streaks + analytics              | `dashboard.html`   |
| POST      | `/books/dashboard/`      | Log today's reading, redirect to `/`  | — (redirects to `/`) |

---

## Data Model

**`books`**

| Column      | Type    | Notes                          |
|-------------|---------|----------------------------------|
| id          | INTEGER | Primary key, autoincrement       |
| title       | TEXT    | Required                          |
| author      | TEXT    | Required                          |
| price       | REAL    | Defaults to 0                     |
| category    | TEXT    | Defaults to `'General'`           |
| created_at  | TEXT    | Set automatically on insert       |

Indexes: `category`, `title` (the two columns most likely to be
filtered or sorted on).

**`checkins`**

| Column        | Type    | Notes                                   |
|---------------|---------|-------------------------------------------|
| id            | INTEGER | Primary key, autoincrement                |
| checkin_date  | TEXT    | `'YYYY-MM-DD'`, **UNIQUE**                |
| created_at    | TEXT    | Set automatically on insert               |

Check-ins are **not tied to a specific book** — this is a general
reading-habit streak (did you read *something* today), not per-book
progress. The `UNIQUE` constraint on `checkin_date` is what prevents
logging the same day twice.

---

## Streak Logic

Implemented in `compute_streaks()` in `app.py`:

- **Longest streak** — scans all check-in dates (sorted, de-duplicated)
  for the longest run of consecutive calendar days.
- **Current streak** — walks backward from the most recent check-in.
  If the last check-in was today or yesterday, the streak is still
  "alive" (yesterday counts as alive since today isn't over yet). If
  the last check-in is 2+ days old, current streak resets to 0 —
  though longest streak is preserved.
- **Day boundary** — uses the server's local `date.today()`. Fine for
  a single-timezone/solo deployment; if you ever deploy across
  timezones, pin an explicit timezone rather than relying on server
  local time.

---

## Known Edge Cases & Limitations

- **Double check-in same day** → blocked by the `UNIQUE` constraint;
  shown as an info message, not an error.
- **Missed day** → breaks `current_streak` but never touches
  `longest_streak`.
- **Deleting a book** → has no effect on check-ins/streaks, since
  they're independent of any specific book.
- **Backfilling a missed day** → not implemented. Only "log today" is
  supported; there's no way to retroactively fix a broken streak.
  Would need a date-picker + validation that the date isn't in the
  future.
- **Invalid price input** → validated server-side; re-renders the form
  with an error flash instead of crashing.

---

## Possible Next Steps

- Per-book "currently reading / finished" status, separate from the
  general streak.
- Backfill/edit check-in dates.
- Search/filter/sort on the home page.
- Pagination once the library grows large.
- Swap the hardcoded `secret_key` in `app.py` for an environment
  variable before deploying anywhere public.
