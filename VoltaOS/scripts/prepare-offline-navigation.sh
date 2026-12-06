#!/bin/sh
# Prepare the Korean map, destination index, and driving graph with internet available.
set -eu

project=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
data="$project/data/offline-navigation"
image=ghcr.io/project-osrm/osrm-backend:26.9-debian
container=volta-offline-routing
source=https://download.geofabrik.de/asia

if docker info >/dev/null 2>&1; then
    docker_command() { docker "$@"; }
else
    docker_command() { sudo docker "$@"; }
fi
mkdir -p "$data"

download() {
    if [ ! -s "$data/$2" ]; then
        curl --fail --location --retry 3 --continue-at - --output "$data/$2.part" "$1"
        mv "$data/$2.part" "$data/$2"
    fi
}

download "$source/south-korea-latest.osm.pbf" south-korea.osm.pbf
download "https://registry.npmjs.org/@inframaps/glyphs-extra/-/glyphs-extra-26.10.20.tgz" glyphs.tgz

if [ ! -s "$data/fonts/noto-sans-light/44032-44287.pbf" ]; then
    mkdir -p "$data/fonts"
    tar -xzf "$data/glyphs.tgz" -C "$data/fonts" --strip-components=1 \
        package/noto-sans-light package/LICENSE
fi

if ! python3 - "$data/places.sqlite" <<'PY'
from pathlib import Path
import sqlite3
import sys

path = Path(sys.argv[1])
if not path.is_file():
    raise SystemExit(1)
with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
    ready = db.execute("SELECT 1 FROM sqlite_master WHERE name='places_compact'").fetchone()
raise SystemExit(0 if ready else 1)
PY
then
    python3 "$project/scripts/build-offline-places.py" "$data/south-korea.osm.pbf" "$data/places.sqlite"
fi

if [ ! -e "$data/osrm-ready" ]; then
    docker_command pull "$image"
    # The stock car profile supports each class separately. Prepare the combination
    # as well so selecting both switches in VoltaOS does not reject the route.
    docker_command run --rm --entrypoint cat "$image" /opt/car.lua > "$data/car-upstream.lua"
    python3 - "$data" <<'PY'
from pathlib import Path
import sys

data = Path(sys.argv[1])
original = (data / "car-upstream.lua").read_text()
line = "        Set {'ferry'}"
assert original.count(line + "\n") == 1, "unexpected OSRM car profile"
profile = original.replace(line + "\n", line + ",\n        Set {'toll', 'ferry'}\n")
(data / "volta-car.lua").write_text('package.path = "/opt/?.lua;"..package.path\n' + profile)
PY
    docker_command run --rm --user "$(id -u):$(id -g)" -v "$data:/data" "$image" \
        osrm-extract -t 2 -p /data/volta-car.lua /data/south-korea.osm.pbf
    docker_command run --rm --user "$(id -u):$(id -g)" -v "$data:/data" "$image" \
        osrm-partition -t 2 /data/south-korea.osrm
    docker_command run --rm --user "$(id -u):$(id -g)" -v "$data:/data" "$image" \
        osrm-customize -t 2 /data/south-korea.osrm
    touch "$data/osrm-ready"
fi

if docker_command container inspect "$container" >/dev/null 2>&1; then
    docker_command start "$container" >/dev/null
else
    docker_command run -d --name "$container" --restart unless-stopped -p 127.0.0.1:5000:5000 \
        --user "$(id -u):$(id -g)" -v "$data:/data:ro" "$image" \
        osrm-routed --mmap --algorithm mld -t 2 /data/south-korea.osrm >/dev/null
fi

download "$source/south-korea/south-korea-shortbread-1.0.mbtiles" south-korea.download.mbtiles

# Publish the tile archive only after both search and routing are available.
route='http://127.0.0.1:5000/route/v1/driving/126.978,37.5665;126.9698,37.5554?overview=false'
response=$(curl --fail --silent --show-error --retry 20 --retry-all-errors --retry-delay 2 \
    --retry-max-time 90 --max-time 5 "$route")
printf '%s\n' "$response" \
    | python3 -c 'import json, sys; assert json.load(sys.stdin)["routes"], "no Seoul smoke route"'
if [ ! -s "$data/south-korea.mbtiles" ]; then
    ln "$data/south-korea.download.mbtiles" "$data/south-korea.mbtiles"
fi
printf 'Offline navigation data is ready in %s\n' "$data"
