#!/usr/bin/env python3
"""Retrieve the seventh source directly from GitHub; never install or execute."""
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen
import zipfile

COMMIT = "ef297c3b2e04c1000c9a1b9df88bc0296423abfb"
URL = "https://github.com/Yuki001/game-dev-skills/archive/" + COMMIT + ".zip"
MAX_BYTES = 256 * 1024 * 1024

def main():
    dest = Path(__file__).resolve().parent / "external-downloads"
    dest.mkdir(exist_ok=True)
    output = dest / ("game-dev-skills-" + COMMIT + ".zip")
    if output.exists():
        print("Already exists:", output)
        return
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest, delete=False) as stream:
            tmp = Path(stream.name)
            with urlopen(URL, timeout=60) as response:
                total = 0
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise ValueError("download exceeds size limit")
                    stream.write(chunk)
        if not zipfile.is_zipfile(tmp):
            raise ValueError("upstream did not return a ZIP")
        # Do not overwrite an existing download; no extraction or code execution.
        os.link(tmp, output)
        print("Downloaded:", output)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)

if __name__ == "__main__":
    main()
