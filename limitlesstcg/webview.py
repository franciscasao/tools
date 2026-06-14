"""Simple read-only web UI for browsing limitlesstcg.db.

Usage:
    python webview.py [--port 8000] [--db limitlesstcg.db]

No extra dependencies -- uses only the standard library.
"""

from __future__ import annotations

import argparse
import html
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from aggregate import AGGREGATION_SQL

DB_PATH = "limitlesstcg.db"

PAGE_SIZE = 100

STYLE = """
<style>
  body { font-family: -apple-system, Helvetica, Arial, sans-serif; margin: 0; padding: 0; color: #222; }
  header { background: #2b2d42; color: #fff; padding: 1rem 1.5rem; }
  header h1 { margin: 0; font-size: 1.3rem; }
  nav { padding: 0.5rem 1.5rem; background: #edf2f4; border-bottom: 1px solid #ccc; }
  nav a { margin-right: 1rem; text-decoration: none; color: #2b2d42; font-weight: 600; }
  nav a.active { text-decoration: underline; }
  main { padding: 1rem 1.5rem; }
  form.search { margin-bottom: 1rem; }
  input[type=text], select { padding: 0.4rem; border: 1px solid #ccc; border-radius: 4px; font-size: 1rem; font-family: inherit; }
  input[type=text] { width: 240px; }
  select { width: 240px; background: #fff; }
  button { padding: 0.4rem 0.8rem; border: 1px solid #888; border-radius: 4px; background: #fff; cursor: pointer; }
  table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
  th, td { border: 1px solid #ddd; padding: 0.4rem 0.6rem; text-align: left; }
  th { background: #f5f5f5; position: sticky; top: 0; }
  th a { color: inherit; text-decoration: none; }
  tr:nth-child(even) { background: #fafafa; }
  .pager { margin-top: 1rem; }
  .pager a, .pager span { margin-right: 0.5rem; }
  .muted { color: #888; font-size: 0.85rem; }
  .num { text-align: right; }
</style>
"""

NAV_ITEMS = [
    ("/", "Overview"),
    ("/scores", "Sellability Scores"),
    ("/deck_cards", "Deck Cards"),
    ("/archetypes", "Archetypes"),
    ("/sets", "Sets"),
]


def render_page(title: str, active_path: str, body: str) -> str:
    nav_html = ""
    for path, label in NAV_ITEMS:
        cls = ' class="active"' if path == active_path else ""
        nav_html += f'<a href="{path}"{cls}>{label}</a>'
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)} - limitlesstcg.db</title>
  {STYLE}
</head>
<body>
  <header><h1>limitlesstcg.db viewer</h1></header>
  <nav>{nav_html}</nav>
  <main>{body}</main>
</body>
</html>"""


def search_form(query: str) -> str:
    return f"""
<form class="search" method="get">
  <input type="text" name="q" placeholder="Search..." value="{html.escape(query)}">
  <button type="submit">Search</button>
</form>"""


def scores_filter_form(query: str, setcode: str, set_options: list) -> str:
    options_html = '<option value="">All sets</option>'
    for code, name in set_options:
        selected = " selected" if code == setcode else ""
        label = f"{code} - {name}" if name else code
        options_html += f'<option value="{html.escape(code)}"{selected}>{html.escape(label)}</option>'
    return f"""
<form class="search" method="get">
  <input type="text" name="q" placeholder="Search..." value="{html.escape(query)}">
  <select name="set">{options_html}</select>
  <button type="submit">Filter</button>
</form>"""


def sort_link(path: str, params: dict, col: str, label: str) -> str:
    new_params = dict(params)
    current_sort = params.get("sort", [""])[0]
    current_dir = params.get("dir", ["asc"])[0]
    new_dir = "desc" if current_sort == col and current_dir == "asc" else "asc"
    new_params["sort"] = [col]
    new_params["dir"] = [new_dir]
    new_params.pop("page", None)
    qs = "&".join(
        f"{k}={html.escape(v[0])}" for k, v in new_params.items() if v and v[0]
    )
    marker = ""
    if current_sort == col:
        marker = " &#9650;" if current_dir == "asc" else " &#9660;"
    return f'<a href="{path}?{qs}">{html.escape(label)}{marker}</a>'


def build_table(rows, columns, path, params, numeric_cols=()):
    if not rows:
        return "<p class='muted'>No results.</p>"
    thead = "".join(
        f"<th>{sort_link(path, params, col, label)}</th>"
        for col, label in columns
    )
    body_rows = ""
    for row in rows:
        cells = ""
        for col, _ in columns:
            value = row[col]
            cls = ' class="num"' if col in numeric_cols else ""
            if value is None:
                value = ""
            elif isinstance(value, float):
                value = f"{value:.4f}"
            cells += f"<td{cls}>{html.escape(str(value))}</td>"
        body_rows += f"<tr>{cells}</tr>"
    return f"<table><thead><tr>{thead}</tr></thead><tbody>{body_rows}</tbody></table>"


def build_pager(path, params, page, total, page_size):
    total_pages = max(1, (total + page_size - 1) // page_size)
    base_params = {k: v for k, v in params.items() if k != "page"}
    qs = "&".join(
        f"{k}={html.escape(v[0])}" for k, v in base_params.items() if v and v[0]
    )
    sep = "&" if qs else ""

    parts = [f'<span class="muted">Page {page} of {total_pages} ({total} rows)</span>']
    if page > 1:
        parts.append(f'<a href="{path}?{qs}{sep}page={page - 1}">&laquo; Prev</a>')
    if page < total_pages:
        parts.append(f'<a href="{path}?{qs}{sep}page={page + 1}">Next &raquo;</a>')
    return f'<div class="pager">{"".join(parts)}</div>'


def get_int(params, key, default):
    try:
        return max(1, int(params.get(key, [str(default)])[0]))
    except (ValueError, TypeError):
        return default


def get_str(params, key, default=""):
    return params.get(key, [default])[0]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # quiet

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        try:
            if path == "/":
                body = self.page_overview()
            elif path == "/archetypes":
                body = self.page_table(
                    table="archetypes",
                    path=path,
                    params=params,
                    columns=[
                        ("deck_id", "Deck ID"),
                        ("name", "Name"),
                        ("is_ex", "ex?"),
                        ("points", "Points"),
                        ("share", "Share %"),
                        ("scraped_at", "Scraped At"),
                    ],
                    search_cols=["deck_id", "name"],
                    default_sort="share",
                    default_dir="desc",
                    numeric_cols={"points", "share", "is_ex"},
                )
            elif path == "/sets":
                body = self.page_table(
                    table="sets",
                    path=path,
                    params=params,
                    columns=[
                        ("setcode", "Set Code"),
                        ("full_name", "Full Name"),
                        ("release_date", "Release Date"),
                    ],
                    search_cols=["setcode", "full_name"],
                    default_sort="release_date",
                    default_dir="desc",
                    numeric_cols=set(),
                )
            elif path == "/deck_cards":
                body = self.page_table(
                    table="deck_cards",
                    path=path,
                    params=params,
                    columns=[
                        ("deck_id", "Deck ID"),
                        ("setcode", "Set"),
                        ("number", "Number"),
                        ("name", "Name"),
                        ("category", "Category"),
                        ("avg_count", "Avg Count"),
                        ("price_usd", "Price USD"),
                    ],
                    search_cols=["deck_id", "setcode", "name", "category"],
                    default_sort="deck_id",
                    default_dir="asc",
                    numeric_cols={"avg_count", "price_usd"},
                )
            elif path == "/scores":
                body = self.page_scores(path, params)
            else:
                self.send_error(404, "Not found")
                return

            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:  # pragma: no cover
            self.send_response(500)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(str(exc).encode("utf-8"))

    def conn(self):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def page_overview(self):
        conn = self.conn()
        counts = {}
        for table in ("archetypes", "sets", "deck_cards"):
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        conn.close()

        rows = "".join(
            f"<tr><td>{html.escape(table)}</td><td class='num'>{count}</td></tr>"
            for table, count in counts.items()
        )
        body = f"""
<h2>Database overview</h2>
<table>
  <thead><tr><th>Table</th><th>Row count</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
<p class="muted">Database file: {html.escape(DB_PATH)}</p>
"""
        return render_page("Overview", "/", body)

    def page_table(self, table, path, params, columns, search_cols, default_sort, default_dir, numeric_cols):
        valid_cols = {col for col, _ in columns}
        sort = get_str(params, "sort", default_sort)
        if sort not in valid_cols:
            sort = default_sort
        direction = get_str(params, "dir", default_dir)
        if direction not in ("asc", "desc"):
            direction = default_dir
        page = get_int(params, "page", 1)
        query = get_str(params, "q", "").strip()

        conn = self.conn()
        where_sql = ""
        sql_params: list = []
        if query:
            like_clauses = " OR ".join(f"{col} LIKE ?" for col in search_cols)
            where_sql = f"WHERE {like_clauses}"
            sql_params = [f"%{query}%"] * len(search_cols)

        total = conn.execute(
            f"SELECT COUNT(*) FROM {table} {where_sql}", sql_params
        ).fetchone()[0]

        offset = (page - 1) * PAGE_SIZE
        rows = conn.execute(
            f"SELECT * FROM {table} {where_sql} ORDER BY {sort} {direction.upper()} "
            f"LIMIT ? OFFSET ?",
            sql_params + [PAGE_SIZE, offset],
        ).fetchall()
        conn.close()

        title = table.replace("_", " ").title()
        body = f"<h2>{html.escape(title)}</h2>"
        body += search_form(query)
        body += build_table(rows, columns, path, params, numeric_cols)
        body += build_pager(path, params, page, total, PAGE_SIZE)
        return render_page(title, path, body)

    def page_scores(self, path, params):
        sort = get_str(params, "sort", "sellability_score")
        direction = get_str(params, "dir", "desc")
        if direction not in ("asc", "desc"):
            direction = "desc"
        page = get_int(params, "page", 1)
        query = get_str(params, "q", "").strip()
        setcode = get_str(params, "set", "").strip()

        columns = [
            ("setcode", "Set"),
            ("number", "Number"),
            ("card_name", "Card"),
            ("category", "Category"),
            ("set_name", "Set Name"),
            ("archetype_count", "Archetypes"),
            ("weighted_demand", "Weighted Demand"),
            ("price_usd", "Price USD"),
            ("sellability_score", "Sellability Score"),
        ]
        valid_cols = {col for col, _ in columns}
        if sort not in valid_cols:
            sort = "sellability_score"

        conn = self.conn()
        # Build on top of the shared aggregation query as a subquery.
        sql = f"SELECT * FROM ({AGGREGATION_SQL.rstrip().rstrip(';')}) t"
        clauses = []
        sql_params: list = []
        if query:
            clauses.append("(card_name LIKE ? OR setcode LIKE ? OR number LIKE ?)")
            sql_params += [f"%{query}%"] * 3
        if setcode:
            clauses.append("setcode = ?")
            sql_params.append(setcode)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)

        count_sql = f"SELECT COUNT(*) FROM ({sql}) c"
        total = conn.execute(count_sql, sql_params).fetchone()[0]

        offset = (page - 1) * PAGE_SIZE
        sql += f" ORDER BY {sort} {direction.upper()} LIMIT ? OFFSET ?"
        rows = conn.execute(sql, sql_params + [PAGE_SIZE, offset]).fetchall()

        set_options = conn.execute(
            "SELECT DISTINCT dc.setcode, s.full_name FROM deck_cards dc "
            "LEFT JOIN sets s ON s.setcode = dc.setcode ORDER BY dc.setcode"
        ).fetchall()
        conn.close()

        body = "<h2>Sellability Scores</h2>"
        body += scores_filter_form(query, setcode, set_options)
        body += build_table(
            rows,
            columns,
            path,
            params,
            numeric_cols={"archetype_count", "weighted_demand", "price_usd", "sellability_score"},
        )
        body += build_pager(path, params, page, total, PAGE_SIZE)
        return render_page("Sellability Scores", path, body)


def main():
    global DB_PATH
    parser = argparse.ArgumentParser(description="Browse limitlesstcg.db in a web UI.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default=DB_PATH)
    args = parser.parse_args()

    DB_PATH = args.db

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Serving {DB_PATH} on http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
