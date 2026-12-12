"""SQLite connection and schema."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY,email TEXT UNIQUE,salt BLOB,password BLOB,admin INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(
 hash TEXT PRIMARY KEY,user_id INTEGER REFERENCES users,expires INTEGER);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY AUTOINCREMENT,code TEXT UNIQUE COLLATE NOCASE,
 name TEXT,venue TEXT,category TEXT,starts REAL,paise INTEGER,seats INTEGER CHECK(seats>=0));
CREATE TABLE IF NOT EXISTS bookings(
 id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users,event_id INTEGER REFERENCES events,
 tickets INTEGER,total INTEGER,created REAL,status TEXT DEFAULT 'confirmed');

CREATE INDEX IF NOT EXISTS booking_history ON bookings(user_id, created DESC);
CREATE INDEX IF NOT EXISTS bookings_by_event ON bookings(event_id);
CREATE TABLE IF NOT EXISTS booking_keys(
 user_id INTEGER NOT NULL REFERENCES users, request_key TEXT NOT NULL,
 booking_id INTEGER NOT NULL REFERENCES bookings, PRIMARY KEY(user_id, request_key));

-- Triggers also protect databases created before these constraints were added.
CREATE TRIGGER IF NOT EXISTS valid_receipt_insert BEFORE INSERT ON bookings
WHEN typeof(NEW.tickets) != 'integer' OR NEW.tickets < 1
 OR NEW.status IS NULL OR NEW.status NOT IN ('confirmed','cancelled')
BEGIN SELECT RAISE(ABORT, 'Invalid booking'); END;
CREATE TRIGGER IF NOT EXISTS valid_receipt_update BEFORE UPDATE ON bookings
WHEN typeof(NEW.tickets) != 'integer' OR NEW.tickets < 1
 OR NEW.status IS NULL OR NEW.status NOT IN ('confirmed','cancelled')
BEGIN SELECT RAISE(ABORT, 'Invalid booking'); END;
"""


def connect(path):
    """Open a connection that returns rows by column name and enforces foreign keys."""
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db
