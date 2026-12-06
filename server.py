"""Local teaching API. Data comes from the Java fixture agent."""
import os
import sqlite3
from contextlib import closing, asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field


DB = Path(os.environ.get("DEMO_DB", Path(__file__).with_name("demo.sqlite3")))
SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    station TEXT NOT NULL, seq INTEGER NOT NULL, program TEXT NOT NULL,
    version TEXT NOT NULL, backup TEXT NOT NULL, PRIMARY KEY(station, seq)
);
"""
class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    station: str = Field(pattern=r"^DEMO-[A-Z0-9-]{1,32}$")
    seq: int = Field(ge=1, le=2_147_483_647)
    program: str = Field(min_length=1, max_length=64)
    version: str = Field(min_length=1, max_length=32)
    backup: Literal["ok", "failed"]


def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    return db


@asynccontextmanager
async def lifespan(app):
    with closing(connect()) as db:
        db.executescript(SCHEMA)
    yield


app = FastAPI(title="ControlSoftware · station telemetry demo", lifespan=lifespan)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/docs")


@app.post("/reports", status_code=201)
def record(report: Report, response: Response):
    values = report.model_dump()
    with closing(connect()) as db, db:
        inserted = db.execute(
            """INSERT INTO reports (station,seq,program,version,backup)
               VALUES (:station,:seq,:program,:version,:backup)
               ON CONFLICT(station,seq) DO NOTHING""", values
        ).rowcount
        if not inserted:
            previous = db.execute("SELECT * FROM reports WHERE station=? AND seq=?",
                                  (report.station, report.seq)).fetchone()
            if dict(previous) != values:
                raise HTTPException(409, "Sequence already belongs to a different report")
            response.status_code = 200
    return {"station": report.station, "seq": report.seq, "stored": bool(inserted)}


@app.get("/stations")
def stations():
    with closing(connect()) as db:
        rows = db.execute("""SELECT r.* FROM reports r JOIN
            (SELECT station, MAX(seq) AS seq FROM reports GROUP BY station) current
            USING(station,seq) ORDER BY station""")
        return [dict(row, attention=row["backup"] == "failed") for row in rows]


@app.get("/stations/{station}/history")
def history(station: str):
    with closing(connect()) as db:
        rows = list(db.execute("SELECT * FROM reports WHERE station=? ORDER BY seq", (station,)))
        if not rows:
            raise HTTPException(404, "Unknown station")
        return [dict(row) for row in rows]
