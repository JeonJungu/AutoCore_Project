"""Build VoltaOS's local destination index from a regional OSM PBF."""
import argparse
from contextlib import closing
from pathlib import Path
import re
import sqlite3

import osmium


WORD = re.compile(r"[^\W_]+")


def compact_text(value):
    return "".join(WORD.findall(value.casefold()))


class Places(osmium.SimpleHandler):
    def __init__(self, database):
        super().__init__()
        self.database = database
        self.pending = []
        self.compact = []
        self.rowid = 0

    def add(self, tags, location):
        street = tags.get("addr:street") or tags.get("addr:place", "")
        number = tags.get("addr:housenumber", "")
        city = tags.get("addr:city", "")
        address = " ".join(x for x in (city, street, number) if x)
        category = next((tags.get(key) for key in ("amenity", "shop", "tourism", "leisure",
                                                   "railway", "office") if tags.get(key)), "")
        name = tags.get("name:ko") or tags.get("name") or (address if street and number else "")
        if not name or not location.valid():
            return
        self.rowid += 1
        self.pending.append((self.rowid, name, address, location.lat, location.lon, category))
        aliases = (tags.get(key, "") for key in
                   ("name", "name:en", "alt_name", "short_name", "official_name", "brand"))
        self.compact.append((self.rowid, compact_text(name), compact_text(address),
                             " ".join(compact_text(alias) for alias in aliases if alias and alias != name)))
        if len(self.pending) == 4096:
            self.flush()

    def flush(self):
        self.database.executemany("INSERT INTO places(rowid, name, address, lat, lon, category) "
                                  "VALUES (?, ?, ?, ?, ?, ?)", self.pending)
        self.database.executemany(
            "INSERT INTO places_compact(rowid, name, address, aliases) VALUES (?, ?, ?, ?)", self.compact)
        self.pending.clear()
        self.compact.clear()

    def node(self, node):
        self.add(node.tags, node.location)

    def way(self, way):
        tags = way.tags
        if not (tags.get("name") or tags.get("name:ko") or tags.get("addr:housenumber")):
            return
        # Use a point on the mapped feature, including ways that represent roads.
        if way.nodes:
            self.add(tags, way.nodes[len(way.nodes) // 2].location)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage = args.output.with_name(args.output.name + ".pending")
    if stage.exists():
        parser.error(f"remove or rename the incomplete index before retrying: {stage}")
    with closing(sqlite3.connect(stage)) as database, database:
        database.execute("""CREATE VIRTUAL TABLE places USING fts5(
            name, address, lat UNINDEXED, lon UNINDEXED, category UNINDEXED, prefix='2 3'
        )""")
        database.execute("""CREATE VIRTUAL TABLE places_compact USING fts5(
            name, address, aliases, tokenize='trigram', content=''
        )""")
        handler = Places(database)
        place_tags = osmium.filter.KeyFilter("name", "name:ko", "addr:housenumber")
        handler.apply_file(str(args.pbf), locations=True, idx="sparse_mem_array", filters=[place_tags])
        handler.flush()
        count = database.execute("SELECT count(*) FROM places").fetchone()[0]
        if not count:
            raise RuntimeError("no named places were found in the OSM extract")
        database.execute("INSERT INTO places(places) VALUES ('optimize')")
        database.execute("INSERT INTO places_compact(places_compact) VALUES ('optimize')")
    stage.replace(args.output)
    print(f"Indexed {count:,} destinations")


if __name__ == "__main__":
    main()
