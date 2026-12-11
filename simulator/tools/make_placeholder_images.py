"""Generates simple placeholder leaf images so the camera unit works out of the box.

Replace them with real PlantVillage test images for the demo (see sample_images/README.md).
Pure standard library: no Pillow needed.
"""
import random
import struct
import sys
import zlib
from pathlib import Path

SIZE = 128


def png(pixels: list[list[tuple[int, int, int]]]) -> bytes:
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in pixels)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def leaf(spots: int, seed: int) -> bytes:
    rng = random.Random(seed)
    spot_list = [(rng.randint(35, 93), rng.randint(25, 103), rng.randint(4, 9)) for _ in range(spots)]
    rows = []
    for y in range(SIZE):
        row = []
        for x in range(SIZE):
            dx, dy = (x - 64) / 40, (y - 64) / 58
            if dx * dx + dy * dy <= 1:
                color = (60, 150 + rng.randint(-10, 10), 50)
                if abs(x - 64) < 2:
                    color = (120, 190, 90)  # midrib
                for sx, sy, r in spot_list:
                    if (x - sx) ** 2 + (y - sy) ** 2 <= r * r:
                        color = (110, 70, 30) if (x - sx) ** 2 + (y - sy) ** 2 > (r - 2) ** 2 else (70, 45, 20)
                row.append(color)
            else:
                row.append((235, 235, 225))
        rows.append(row)
    return png(rows)


def main(out_dir: Path) -> None:
    (out_dir / "healthy").mkdir(parents=True, exist_ok=True)
    (out_dir / "diseased").mkdir(parents=True, exist_ok=True)
    for i in range(2):
        (out_dir / "healthy" / f"placeholder_healthy_{i + 1}.png").write_bytes(leaf(0, i))
        (out_dir / "diseased" / f"placeholder_spots_{i + 1}.png").write_bytes(leaf(6 + 3 * i, 100 + i))
    print(f"Wrote placeholder images to {out_dir}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "sample_images")
