"""
Book Tracker - a minimal Flask + Jinja + SQLite app.

Run with:
    python app.py

First run creates storage/db.sqlite automatically.
"""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, g, render_template, request, redirect, url_for, flash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "storage" / "db.sqlite"

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-me"  # change before deploying anywhere real


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_db():
    """Return a request-scoped SQLite connection. Rows come back dict-like."""
    if "db" not in g:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create tables if they don't exist yet. Safe to call every startup."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS books (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            author      TEXT    NOT NULL,
            price       REAL    NOT NULL DEFAULT 0,
            category    TEXT    NOT NULL DEFAULT 'General',
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_books_category ON books(category);
        CREATE INDEX IF NOT EXISTS idx_books_title    ON books(title);

        -- One row per calendar day the user marked "read today".
        -- Not tied to a specific book on purpose: it's a habit/streak
        -- tracker for the reading practice as a whole, not per-book progress.
        CREATE TABLE IF NOT EXISTS checkins (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            checkin_date  TEXT    NOT NULL UNIQUE,   -- 'YYYY-MM-DD', local date
            created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_checkins_date ON checkins(checkin_date);
        """
    )
    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Streak calculation
# ---------------------------------------------------------------------------
def compute_streaks(checkin_dates):
    """
    checkin_dates: iterable of `date` objects (any order, dupes OK).
    Returns (current_streak, longest_streak) as integers.

    Definitions:
      - A "streak" is a run of consecutive calendar days that each have
        a checkin (no gaps).
      - longest_streak: the longest such run anywhere in history.
      - current_streak: the run ending "now". If the last checkin was
        today or yesterday, we count back from there. If the last
        checkin is 2+ days old, the streak is broken -> 0.
        (Yesterday still counts as "alive" because today isn't over yet
        - see the day-boundary note in the writeup below.)
    """
    if not checkin_dates:
        return 0, 0

    dates = sorted(set(checkin_dates))

    # Longest streak: scan for consecutive runs across all history.
    longest = 1
    run = 1
    for i in range(1, len(dates)):
        if dates[i] - dates[i - 1] == timedelta(days=1):
            run += 1
        else:
            run = 1
        longest = max(longest, run)

    # Current streak: walk backwards from the most recent checkin.
    today = date.today()
    last = dates[-1]

    if (today - last).days > 1:
        return 0, longest

    current = 1
    for i in range(len(dates) - 1, 0, -1):
        if dates[i] - dates[i - 1] == timedelta(days=1):
            current += 1
        else:
            break

    return current, longest


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    db = get_db()
    books = db.execute("SELECT * FROM books ORDER BY created_at DESC").fetchall()
    return render_template("home.html", books=books)


@app.route("/books/add/", methods=["GET", "POST"])
def add_book():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        price_raw = request.form.get("price", "").strip()
        category = request.form.get("category", "").strip() or "General"

        if not title or not author:
            flash("Title and author are required.", "error")
            return render_template("add_books.html", form=request.form), 400

        try:
            price = float(price_raw) if price_raw else 0.0
        except ValueError:
            flash("Price must be a number.", "error")
            return render_template("add_books.html", form=request.form), 400

        db = get_db()
        db.execute(
            "INSERT INTO books (title, author, price, category) VALUES (?, ?, ?, ?)",
            (title, author, price, category),
        )
        db.commit()
        flash(f'"{title}" added to your library.', "success")
        return redirect(url_for("home"))

    return render_template("add_books.html", form={})


@app.route("/books/edit/<int:book_id>/", methods=["GET", "POST"])
def edit_book(book_id):
    db = get_db()
    book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if book is None:
        flash("That book no longer exists.", "error")
        return redirect(url_for("home"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        price_raw = request.form.get("price", "").strip()
        category = request.form.get("category", "").strip() or "General"

        if not title or not author:
            flash("Title and author are required.", "error")
            return render_template("edit_book.html", book=book), 400

        try:
            price = float(price_raw) if price_raw else 0.0
        except ValueError:
            flash("Price must be a number.", "error")
            return render_template("edit_book.html", book=book), 400

        db.execute(
            "UPDATE books SET title = ?, author = ?, price = ?, category = ? WHERE id = ?",
            (title, author, price, category, book_id),
        )
        db.commit()
        flash("Book updated.", "success")
        return redirect(url_for("home"))

    return render_template("edit_book.html", book=book)


@app.route("/books/delete/<int:book_id>/", methods=["POST"])
def delete_book(book_id):
    db = get_db()
    book = db.execute("SELECT title FROM books WHERE id = ?", (book_id,)).fetchone()
    db.execute("DELETE FROM books WHERE id = ?", (book_id,))
    db.commit()
    if book:
        flash(f'"{book["title"]}" deleted.', "success")
    else:
        flash("That book was already gone.", "info")
    return redirect(url_for("home"))


@app.route("/books/<int:book_id>/")
def book_details(book_id):
    db = get_db()
    book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if book is None:
        flash("That book no longer exists.", "error")
        return redirect(url_for("home"))
    return render_template("details.html", book=book)


@app.route("/books/dashboard/", methods=["GET"])
def dashboard():
    db = get_db()

    total_books = db.execute("SELECT COUNT(*) FROM books").fetchone()[0]

    by_category = [
        dict(row)
        for row in db.execute(
            """SELECT category, COUNT(*) AS count
               FROM books GROUP BY category ORDER BY count DESC"""
        ).fetchall()
    ]

    checkin_rows = db.execute(
        "SELECT checkin_date FROM checkins ORDER BY checkin_date ASC"
    ).fetchall()
    checkin_dates = [date.fromisoformat(r["checkin_date"]) for r in checkin_rows]

    current_streak, longest_streak = compute_streaks(checkin_dates)

    today = date.today()
    checked_in_today = today in checkin_dates

    # Last 30 days, for a simple bar/heat chart on the dashboard.
    last_30 = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        last_30.append({"date": d.isoformat(), "done": 1 if d in checkin_dates else 0})

    return render_template(
        "dashboard.html",
        total_books=total_books,
        by_category=by_category,
        current_streak=current_streak,
        longest_streak=longest_streak,
        checked_in_today=checked_in_today,
        last_30=last_30,
    )


@app.route("/books/dashboard/", methods=["POST"])
def dashboard_checkin():
    """Log today's reading completion. Redirects back to home per spec."""
    db = get_db()
    today_str = date.today().isoformat()
    try:
        db.execute("INSERT INTO checkins (checkin_date) VALUES (?)", (today_str,))
        db.commit()
        flash("Today's reading logged. Streak updated!", "success")
    except sqlite3.IntegrityError:
        # UNIQUE(checkin_date) caught a duplicate check-in for today.
        flash("You already logged today - come back tomorrow.", "info")
    return redirect(url_for("home"))


init_db()

if __name__ == "__main__":
    app.run(debug=True)