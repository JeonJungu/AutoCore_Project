"""Serve map resources from the Korea offline data package."""
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from flask import Response, jsonify, send_from_directory

ROOT = Path(__file__).resolve().parent.parent / "data" / "offline-navigation"
TILES = ROOT / "south-korea.mbtiles"
PLACES = ROOT / "places.sqlite"
BASE = "http://127.0.0.1:9098/offline"
CREDIT = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
SEARCH_CANDIDATE_LIMIT = 800


def connect_readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _style(light):
    # Use the same dark neutral background as VoltaOS's MapLibre view.
    if light:
        background, water, green, building = "#f2f2f2", "#bccdd9", "#dfe6dc", "#dad8d6"
        edge, minor, major, label = "#b7b7b7", "#ffffff", "#eeeee9", "#404040"
    else:
        background, water, green, building = "#141414", "#1b242d", "#1b211c", "#242424"
        edge, minor, major, label = "#1b1b1b", "#343434", "#555555", "#cccccc"

    layers = [{"id": "background", "type": "background",
               "paint": {"background-color": background}}]
    for source_layer, color in (("ocean", water), ("water_polygons", water),
                                ("buildings", building)):
        layers.append({"id": source_layer, "type": "fill", "source": "korea",
                       "source-layer": source_layer, "paint": {"fill-color": color}})
    layers.insert(1, {"id": "green-space", "type": "fill", "source": "korea",
                      "source-layer": "land",
                      "filter": ["match", ["get", "kind"], ["forest", "park", "grass", "wood",
                                                            "recreation_ground", "meadow"], True, False],
                      "paint": {"fill-color": green}})
    layers.append({"id": "waterways", "type": "line", "source": "korea",
                   "source-layer": "water_lines", "paint": {"line-color": water, "line-width": 1}})

    main_road = ["match", ["get", "kind"], ["motorway", "trunk", "primary", "secondary",
                                           "motorway_link", "trunk_link", "primary_link"], True, False]
    street_width = ["interpolate", ["linear"], ["zoom"], 5, ["case", main_road, 0.8, 0.25],
                    14, ["case", main_road, 2.8, 1.3], 18, ["case", main_road, 12, 6]]
    for name, color, width in (("street-casing", edge, 2), ("streets", ["case", main_road, major, minor], 0)):
        line_width = street_width if not width else street_width[:]
        if width:
            for index in (4, 6, 8):
                line_width[index] = ["+", line_width[index], width]
        layers.append({"id": name, "type": "line", "source": "korea", "source-layer": "streets",
                       "layout": {"line-cap": "round", "line-join": "round"},
                       "paint": {"line-color": color, "line-width": line_width}})

    for name, placement, size, zoom in (("place_labels", "point", 14, 4),
                                         ("street_labels", "line", 11, 13)):
        layers.append({"id": name, "type": "symbol", "source": "korea", "source-layer": name,
                       "minzoom": zoom, "layout": {"symbol-placement": placement,
                           "text-field": ["coalesce", ["get", "name"], ["get", "ref"], ""],
                           "text-font": ["noto-sans-light"], "text-size": size},
                       "paint": {"text-color": label, "text-halo-color": background,
                                 "text-halo-width": 1.2}})
    return {"version": 8, "name": "VoltaOS Korea " + ("Light" if light else "Dark"),
            "glyphs": BASE + "/fonts/{fontstack}/{range}.pbf",
            "sources": {"korea": {"type": "vector", "tiles": [BASE + "/tiles/{z}/{x}/{y}.pbf"],
                                  "minzoom": 0, "maxzoom": 14, "attribution": CREDIT}},
            "layers": layers}


def style(theme):
    if not TILES.is_file():
        return jsonify(error="Offline map archive is missing"), 503
    response = jsonify(_style(theme == "light"))
    response.headers["Cache-Control"] = "no-store"
    return response


def tile(z, x, y):
    if z > 14 or x >= (1 << z) or y >= (1 << z):
        return Response(status=404)
    try:
        archive = TILES.stat()
    except FileNotFoundError:
        return Response(status=503)
    data = _tile_data(TILES, (archive.st_ino, archive.st_mtime_ns, archive.st_size), z, x, y)
    response = Response(data, content_type="application/x-protobuf")
    if data.startswith(b"\x1f\x8b"):
        response.headers["Content-Encoding"] = "gzip"
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response


@lru_cache(maxsize=64)
def _tile_data(path, archive_version, z, x, y):
    with closing(connect_readonly(path)) as db:
        row = db.execute(
            "SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?",
            (z, x, (1 << z) - 1 - y)).fetchone()
    return row[0] if row else b""


def glyph(fontstack, glyph_range):
    return send_from_directory(ROOT / "fonts", f"{fontstack}/{glyph_range}.pbf",
                               mimetype="application/x-protobuf")


def _search_index(path, query, expression, compact, lat, lon):
    with closing(connect_readonly(path)) as db:
        # Broad prefixes can match a whole city's addresses on a Pi's SD card.
        # Prefer name matches in that case and bound the rows read for ranking.
        broad = db.execute("""
            SELECT rowid FROM places WHERE places MATCH ? LIMIT 1 OFFSET ?
        """, (expression, SEARCH_CANDIDATE_LIMIT)).fetchone()
        if broad:
            names = f'name : ({expression})'
            if db.execute("SELECT rowid FROM places WHERE places MATCH ? LIMIT 1", (names,)).fetchone():
                expression = names
        rows = db.execute("""
            WITH candidates AS MATERIALIZED (
                SELECT rowid FROM places WHERE places MATCH ? LIMIT ?
            )
            SELECT name, address, lat, lon, category FROM (
                SELECT name, address, lat, lon, category, name = ? COLLATE NOCASE AS exact
                FROM candidates JOIN places ON places.rowid = candidates.rowid
            )
            ORDER BY exact DESC, (lat - ?) * (lat - ?) + 0.64 * (lon - ?) * (lon - ?)
            LIMIT 45
        """, (expression, SEARCH_CANDIDATE_LIMIT, query, lat, lat, lon, lon)).fetchall()
        if len(compact) >= 3 and db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='places_compact'"
        ).fetchone():
            rows.extend(db.execute("""
                WITH candidates AS MATERIALIZED (
                    SELECT rowid FROM places_compact WHERE places_compact MATCH ? LIMIT ?
                )
                SELECT p.name, p.address, p.lat, p.lon, p.category
                FROM candidates JOIN places AS p ON p.rowid = candidates.rowid
                ORDER BY (lat - ?) * (lat - ?) + 0.64 * (lon - ?) * (lon - ?)
                LIMIT 45
            """, (f'"{compact}"', SEARCH_CANDIDATE_LIMIT, lat, lat, lon, lon)).fetchall())
    return rows


def search(query, lat, lon):
    words = re.findall(r"[^\W_]+", query[:120].casefold())[:8]
    if not words:
        return []
    expression = " ".join(f'"{word}"*' for word in words)
    compact = "".join(words)
    if len(words) > 1:
        expression += f' OR "{compact}"*'
    rows = []
    for path in (PLACES, PLACES.with_name("places_semas.sqlite")):
        if path.is_file():
            rows.extend(_search_index(path, query, expression, compact, lat, lon))

    def priority(row):
        name, address, plat, plon, _ = row
        label = "".join(re.findall(r"[^\W_]+", name.casefold()))
        exact_number = compact[-1].isdigit() and "".join(
            re.findall(r"[^\W_]+", address.casefold())).endswith(compact)
        return (label != compact, not exact_number, not label.startswith(compact),
                (plat - lat) ** 2 + 0.64 * (plon - lon) ** 2)

    results, seen = [], set()
    for name, address, plat, plon, category in sorted(rows, key=priority):
        identity = (name, round(plat, 3), round(plon, 3))
        if identity in seen:
            continue
        seen.add(identity)
        results.append({"name": name, "address": address, "lat": plat, "lon": plon,
                        "category": category, "isBusiness": bool(category)})
        if len(results) == 15:
            break
    return results
