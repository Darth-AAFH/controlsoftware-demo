# ControlSoftware · station monitoring demo

A Java 17 agent sends synthetic station reports over HTTP to a Python FastAPI service. SQLite stores report history. The API shows the latest program version, backup result and attention flag for each station. This standalone teaching implementation uses fabricated identifiers.

## Run it

Install a JDK 17+ with `java` on PATH and Python 3.10+. From a fresh checkout, optionally activate a virtual environment, then run:

```shell
python -m pip install -r requirements.txt
python run_demo.py --keep-open
```

Open the local URL printed by the runner. Use **GET /stations** in the interactive documentation to see three benches. Bench B recovers from a failed backup after its second report. Bench C still needs attention. Use **GET /stations/DEMO-BENCH-B/history** to see both versions. Ctrl+C closes the server. The runner uses a temporary database; its restart check reopens the same file.

## Run each side separately

```shell
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

In another terminal run `java StationAgent.java http://127.0.0.1:8000`. Browse to <http://127.0.0.1:8000/docs>. Manual mode keeps data in `demo.sqlite3` between runs. Set `DEMO_DB` to choose a different database file.

## How a report travels

```text
Java agent -- POST /reports (JSON) --> FastAPI --> SQLite: reports
Engineer   -- GET /stations -------> FastAPI --> highest sequence per station
```

The pair of station ID and sequence number identifies one report. A new report returns 201, an identical resend returns 200, and a different payload with the same identity returns 409. Using the highest sequence keeps a delayed older report from replacing a newer station status.

Run `python run_demo.py` for the automated end-to-end checks. [More engineering demos](https://github.com/Darth-AAFH/manufacturing-software-lab) · [Catálogo](https://github.com/Darth-AAFH/Darth-AAFH/blob/main/PROJECTS.md)
