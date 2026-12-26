"""Database store singleton (SQLite locally / PostgreSQL via DATABASE_URL)."""

from __future__ import annotations

from app.db.database import SQLStore

# Alias kept for backward compatibility with existing imports/tests
DemoStore = SQLStore

store = SQLStore()
