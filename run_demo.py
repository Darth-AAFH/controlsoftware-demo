"""Start a local API, run the Java agent, then verify API and storage behavior."""
import argparse
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


def request(url, body=None):
    raw = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=raw, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=3) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


@contextmanager
def serving(db, port):
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1",
                             "--port", str(port), "--log-level", "warning"], cwd=ROOT,
                            env={**os.environ, "DEMO_DB": str(db)})
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("API stopped during startup")
            try:
                if request(url + "/stations")[0] == 200:
                    break
            except (URLError, TimeoutError):
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("Timed out waiting for API")
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def demo(keep_open):
    with TemporaryDirectory() as folder:
        db = Path(folder) / "fleet.sqlite3"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with serving(db, port) as url:
            for code in (201, 200):
                result = subprocess.run(["java", str(ROOT / "StationAgent.java"), url], check=True,
                                        capture_output=True, text=True, timeout=75)
                replies = result.stdout.strip().splitlines()
                assert len(replies) == 4 and all(line.startswith(f"{code} ") for line in replies), replies
                print(result.stdout, end="")
            _, latest = request(url + "/stations")
            assert [(r["station"], r["seq"], r["attention"]) for r in latest] == [
                ("DEMO-BENCH-A", 1, False), ("DEMO-BENCH-B", 2, False), ("DEMO-BENCH-C", 1, True)]
            _, history = request(url + "/stations/DEMO-BENCH-B/history")
            assert [r["backup"] for r in history] == ["failed", "ok"]
            assert request(url + "/reports", dict(history[0], backup="ok"))[0] == 409
            assert request(url + "/reports", dict(history[0], seq=0))[0] == 422
            assert request(url + "/stations/DEMO-MISSING/history")[0] == 404
        with closing(sqlite3.connect(db)) as conn:
            assert conn.execute("SELECT count(*) FROM reports").fetchone()[0] == 4
        with serving(db, port) as url:
            assert request(url + "/stations")[1] == latest
            print(json.dumps(latest, indent=2))
            print("PASS: Java -> HTTP -> FastAPI -> SQLite; duplicate, conflict and restart checks.")
            if keep_open:
                print(f"Open {url}/docs or {url}/stations. Press Ctrl+C to stop.", flush=True)
                try:
                    while True:
                        time.sleep(1)
                except KeyboardInterrupt:
                    pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep-open", action="store_true")
    demo(parser.parse_args().keep_open)
