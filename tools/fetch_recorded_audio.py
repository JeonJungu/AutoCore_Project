"""Fetch the two credited CC BY 3.0 comparison packs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen


REPOSITORY = "justinagaudelli-eng/supercar-engine-sound"
PACKS = ("765lt", "temerario")
LOOP_NAME = re.compile(r"(?:on|off)_[0-9]{3,5}\.wav")


def get(url):
    request = Request(url, headers={"User-Agent": "AutoCore recorded audio setup"})
    with urlopen(request, timeout=25) as response:
        return response.read()


def fetch_pack(audio_root, preset, source):
    target = audio_root / preset
    if target.exists():
        existing = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        if all((target / item["file"]).is_file() for item in existing["loops"]):
            print(f"{preset}: existing pack retained")
            return
        raise FileExistsError(f"{target} is incomplete; move it away to refresh")
    base = f"{source}/public/samples/{preset}"
    manifest = json.loads(get(f"{base}/manifest.json"))
    manifest["source"] = base
    if not manifest.get("credits") or any(item["license"] != "CC BY 3.0" for item in manifest["credits"]):
        raise ValueError(f"Missing or unexpected recording credits in {preset}")

    def fetch_loop(entry):
        filename = entry["file"]
        if not LOOP_NAME.fullmatch(filename):
            raise ValueError(f"Unexpected loop filename: {filename}")
        data = get(f"{base}/{filename}")
        if not data.startswith(b"RIFF") or data[8:12] != b"WAVE":
            raise ValueError(f"{filename} is not a WAV")
        return filename, data

    with TemporaryDirectory(dir=audio_root) as temporary:
        folder = Path(temporary) / preset
        folder.mkdir()
        with ThreadPoolExecutor(max_workers=4) as pool:
            for filename, data in pool.map(fetch_loop, manifest["loops"]):
                (folder / filename).write_bytes(data)
        (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        folder.rename(target)
    print(f"{preset}: {len(manifest['loops'])} CC BY-referenced WAV loops")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio_root", type=Path)
    args = parser.parse_args()
    args.audio_root.mkdir(parents=True, exist_ok=True)
    revision = json.loads(get(f"https://api.github.com/repos/{REPOSITORY}/commits/main"))["sha"]
    source = f"https://raw.githubusercontent.com/{REPOSITORY}/{revision}"
    for preset in PACKS:
        fetch_pack(args.audio_root, preset, source)


if __name__ == "__main__":
    main()
