import csv
import hashlib
import io
import zipfile

import httpx

DUMP_URL = "https://api.jolpi.ca/data/dumps/download/"
FILE_URL = "https://api.jolpi.ca/data/dumps/download/delayed/?dump_type=csv"
UPLOADED_AT = "2030-03-20T10:00:00Z"


def table(columns, *rows):
    names = columns.split()
    return [dict(zip(names, row.split("|"), strict=True)) for row in rows]


def session_entry(entry_id, round_entry_id, session_id, **values):
    names = ["grid", "is_classified", "laps_completed", "points", "position", "status"]
    row = dict.fromkeys(names, "") | {"is_classified": "t"}
    ids = {"id": entry_id, "round_entry_id": round_entry_id, "session_id": session_id}
    return ids | row | values


def default_tables():
    return {
        "season": table("id year", "1|1990", "2|2030"),
        "circuit": table("id reference", "1|ring"),
        "round": table(
            "id season_id number date name is_cancelled circuit_id",
            "1|1|1|1990-03-01|Old Prix|f|1",
            "2|2|1|2030-03-01|First Prix|f|1",
            "3|2|2|2030-03-15|Cancelled Prix|t|1",
        ),
        "driver": table(
            "id reference abbreviation date_of_birth forename surname",
            "1|alpha|ALP|2000-01-02|Test|Alpha",
            "2|bravo|||Test|Bravo",
        ),
        "team": table("id name reference", "1|Team|team"),
        "teamdriver": table("id driver_id team_id", "1|1|1", "2|2|1"),
        "roundentry": table(
            "id car_number round_id team_driver_id", "1|7|1|1", "2|7|2|1", "3||2|2"
        ),
        "session": table(
            "id round_id number type is_cancelled",
            "1|1|1|R|f",
            "2|2|1|Q1|f",
            "3|2|2|Q2|f",
            "4|2|3|SR|f",
            "5|2|4|R|f",
            "6|2|5|FP1|f",
        ),
        "sessionentry": [
            session_entry("1", "1", "1", status="0", position="1"),
            session_entry("2", "2", "2", status="0", position="2"),
            session_entry("3", "3", "2", status="0", position="1"),
            session_entry("4", "2", "3", status="0", position="1"),
            session_entry("5", "2", "4", status="1", position="2", grid="3", points="7"),
            session_entry(
                "6", "2", "5", status="0", position="1", grid="1", points="25", laps_completed="6"
            ),
            session_entry("7", "3", "5", status="11", is_classified="f", position="2"),
            session_entry("8", "2", "6", status="0"),
        ],
        "lap": table(
            "id session_entry_id number time is_deleted",
            "1|2||00:01:21.500|f",
            "2|4||00:01:20.25|f",
            "3|4||00:01:19.000|t",
            "11|6|1|00:01:50.000|f",
            "12|6|2|00:01:30.000|f",
            "13|6|3|00:01:31.000|f",
            "14|6|4|00:01:35.000|f",
            "15|6|5|00:01:34.000|f",
            "16|6|6|00:01:32.000|f",
            "17|7|1|00:01:52.000|f",
        ),
        "pitstop": table("duration lap_id session_entry_id", "00:00:22.500|14|6"),
    }


def build_dump(tables=None, shuffle=False):
    tables = tables or default_tables()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, rows in tables.items():
            columns = list(rows[0])
            if shuffle:
                columns = ["extra", *reversed(columns)]
            text = io.StringIO()
            writer = csv.DictWriter(text, columns, restval="x")
            writer.writeheader()
            writer.writerows(rows)
            archive.writestr(f"formula_one_{name}.csv", text.getvalue())
    return buffer.getvalue()


def metadata(content, sha256=None):
    entry = {
        "file_hash": sha256 or hashlib.sha256(content).hexdigest(),
        "uploaded_at": UPLOADED_AT,
        "download_url": FILE_URL,
    }
    return {"delayed_dumps": {"csv": entry}}


def dump_handler(content, sha256=None, requests=None):
    def handle(request):
        if requests is not None:
            requests.append(str(request.url))
        if str(request.url) == DUMP_URL:
            return httpx.Response(200, json=metadata(content, sha256))
        if str(request.url) == FILE_URL:
            return httpx.Response(200, content=content)
        return httpx.Response(404)

    return handle
