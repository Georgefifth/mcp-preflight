#!/usr/bin/env python3
"""Check OpenCode image delivery with two synthetic PNGs, one call per model."""
import argparse
import json
import random
import struct
import subprocess
import zlib

from review_stage import ModelUnavailable, call_opencode


def color_png(color):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    size = 64
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\x00" + bytes(color) * size) * size))
            + chunk(b"IEND", b""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", help="OpenCode provider/model IDs")
    args = parser.parse_args()
    palette = {"red": (255, 0, 0), "green": (0, 230, 0), "blue": (0, 0, 255),
               "yellow": (255, 255, 0), "black": (0, 0, 0), "white": (255, 255, 255)}
    prompt = ('Identify the colors of the attached images. Reply with exactly one JSON object '
              'with keys A1 and B1 and a lowercase English color name for each. '
              'Return unknown if you cannot see the image.')
    verified = []
    for model in dict.fromkeys(args.models):
        expected = dict(zip(("A1", "B1"), random.SystemRandom().sample(list(palette), 2)))
        images = {name: color_png(palette[color]) for name, color in expected.items()}
        try:
            verdict = call_opencode(model, prompt, 60, None, images)
        except (OSError, ValueError, ModelUnavailable, subprocess.TimeoutExpired) as error:
            print(f"{model}: {error}", flush=True)
            continue
        if verdict == expected:
            verified.append(model)
        else:
            print(f"{model}: the image identification check did not pass", flush=True)
    print(json.dumps({"vision_models": verified}))
    return 0 if len(verified) == len(set(args.models)) else 2


if __name__ == "__main__":
    raise SystemExit(main())
