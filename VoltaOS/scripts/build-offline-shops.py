"""Import the SEMAS nationwide shop CSV release into a VoltaOS search index."""
import argparse
import csv
from contextlib import closing
from io import TextIOWrapper
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZipFile


REQUIRED = {"상호명", "도로명주소", "경도", "위도"}
WORDS = re.compile(r"[^\W_]+")


def compact(value):
    return "".join(WORDS.findall(value.casefold()))


def rows(stream):
    reader = csv.DictReader(stream)
    if not REQUIRED.issubset(reader.fieldnames or ()):
        raise ValueError("SEMAS CSV columns are missing")
    for row in reader:
        name = (row.get("상호명") or "").strip()
        branch = (row.get("지점명") or "").strip()
        road = (row.get("도로명주소") or "").strip()
        parcel = (row.get("지번주소") or "").strip()
        category = (row.get("상권업종소분류명") or "상가").strip()
        if not name:
            continue
        try:
            lon, lat = float(row["경도"]), float(row["위도"])
        except (TypeError, ValueError):
            continue
        if not (32 <= lat <= 39 and 124 <= lon <= 133):
            continue
        label = f"{name} {branch}" if branch and compact(branch) not in compact(name) else name
        yield label, road or parcel, lat, lon, category, parcel


def add_rows(db, source, count):
    data, index = [], []
    for count, (name, address, lat, lon, category, parcel) in enumerate(source, count + 1):
        data.append((count, name, address, lat, lon, category))
        index.append((count, compact(name), compact(address), compact(parcel) if parcel != address else ""))
        if len(data) == 8192:
            write_batch(db, data, index)
    write_batch(db, data, index)
    return count


def write_batch(db, data, index):
    db.executemany("INSERT INTO places(rowid, name, address, lat, lon, category) VALUES (?, ?, ?, ?, ?, ?)", data)
    db.executemany("INSERT INTO places_compact(rowid, name, address, aliases) VALUES (?, ?, ?, ?)", index)
    data.clear()
    index.clear()


def build(source, output):
    # Build on the destination volume and publish the complete database at once.
    with TemporaryDirectory(prefix="semas-index-", dir=output.parent) as temporary:
        staged = Path(temporary) / "shops.sqlite"
        with closing(sqlite3.connect(staged)) as db, db:
            db.executescript("""
                CREATE VIRTUAL TABLE places USING fts5(
                    name, address, lat UNINDEXED, lon UNINDEXED, category UNINDEXED, prefix='2 3');
                CREATE VIRTUAL TABLE places_compact USING fts5(
                    name, address, aliases, tokenize='trigram', content='');
            """)
            count = 0
            if source.suffix.lower() == ".csv":
                with source.open(encoding="utf-8-sig", newline="") as stream:
                    count = add_rows(db, rows(stream), count)
            else:
                with ZipFile(source) as archive:
                    for member in archive.infolist():
                        if member.is_dir() or not member.filename.lower().endswith(".csv"):
                            continue
                        with TextIOWrapper(archive.open(member), encoding="utf-8-sig", newline="") as stream:
                            count = add_rows(db, rows(stream), count)
                        print(f"{member.filename}: {count:,} rows indexed", flush=True)
            if not count:
                raise ValueError("No shops with valid coordinates found")
            db.execute("INSERT INTO places(places) VALUES ('optimize')")
            db.execute("INSERT INTO places_compact(places_compact) VALUES ('optimize')")
        staged.replace(output)
    print(f"Published {count:,} shops in {output}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Official UTF-8 ZIP or CSV")
    parser.add_argument("output", type=Path, help="Path to places_semas.sqlite")
    args = parser.parse_args()
    build(args.source, args.output)
