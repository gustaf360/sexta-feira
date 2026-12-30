"""Gera sexta-feira.ico (PNG dentro de ICO) só com a biblioteca padrão.

O repositório não carrega binários pelo caminho de publicação usado;
o ícone nasce no robô de compilação, antes do PyInstaller.
"""
import struct, zlib
from pathlib import Path

def png(size=256):
    cx = cy = size / 2
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            if d < size * 0.16:
                r, g, b, a = 190, 242, 255, 255      # núcleo
            elif size * 0.30 < d < size * 0.36:
                r, g, b, a = 14, 165, 233, 255       # anel interno
            elif size * 0.44 < d < size * 0.48:
                r, g, b, a = 2, 132, 199, 255        # anel externo
            elif d < size * 0.5:
                r, g, b, a = 3, 20, 38, 255          # fundo
            else:
                r, g, b, a = 0, 0, 0, 0
            row += bytes((r, g, b, a))
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

def main():
    img = png()
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(img), 22)
    Path(__file__).with_name("sexta-feira.ico").write_bytes(header + entry + img)
    print("sexta-feira.ico gerado")

if __name__ == "__main__":
    main()
