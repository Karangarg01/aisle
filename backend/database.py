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
"""


def connect(path):
    """Open a connection that returns rows by column name and enforces foreign keys."""
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db
