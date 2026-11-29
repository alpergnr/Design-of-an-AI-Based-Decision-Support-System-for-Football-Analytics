"""Read text from the supplied Word binary reference without running Office/macros.

Task-specific extraction of Word 97+ FIB/CLX text pieces, not a layout converter.
Original file is read only; the extracted text does not preserve formatting.
"""

from pathlib import Path
import struct


SOURCE = Path("C:/Users/Lenovo/Downloads/DD-050-Matematik Mühendisliği bitirme Çalışması ve Matematik Mühendisliğinde Tasarım Uygulaması Hazırlama Esasları.doc")
DESTINATION = Path(__file__).resolve().parents[1] / "thesis/reference/DD-050_extracted.txt"


def main():
    data = SOURCE.read_bytes()
    if data[:8] != bytes.fromhex("d0cf11e0a1b11ae1"):
        raise ValueError("Expected an OLE compound document")
    u16 = lambda block, at: struct.unpack_from("<H", block, at)[0]
    u32 = lambda block, at: struct.unpack_from("<I", block, at)[0]
    sector_size = 1 << u16(data, 30)
    mini_size = 1 << u16(data, 32)
    if u32(data, 72) != 0:
        raise ValueError("This small-reference extractor does not support extended DIFAT")
    sector = lambda index: data[(index + 1) * sector_size:(index + 2) * sector_size]
    fat_ids = [value for value in struct.unpack_from("<109I", data, 76) if value < 0xFFFFFFFA]
    fat = []
    for identifier in fat_ids:
        fat.extend(struct.unpack("<" + "I" * (sector_size // 4), sector(identifier)))

    def chain(start, allocation, read_sector):
        output, visited = [], set()
        while start < 0xFFFFFFFA:
            if start in visited or start >= len(allocation):
                raise ValueError("Invalid or cyclic stream allocation")
            visited.add(start)
            output.append(read_sector(start))
            start = allocation[start]
        return b"".join(output)

    directory = chain(u32(data, 48), fat, sector)
    entries = {}
    for at in range(0, len(directory), 128):
        block = directory[at:at + 128]
        name_length = u16(block, 64)
        if name_length < 2:
            continue
        name = block[:name_length - 2].decode("utf-16le")
        entries[name] = {"start": u32(block, 116), "size": struct.unpack_from("<Q", block, 120)[0], "type": block[66]}
    root = next(entry for entry in entries.values() if entry["type"] == 5)
    mini_stream = chain(root["start"], fat, sector)[:root["size"]]
    mini_fat_bytes = chain(u32(data, 60), fat, sector)
    mini_fat = list(struct.unpack("<" + "I" * (len(mini_fat_bytes) // 4), mini_fat_bytes)) if mini_fat_bytes else []

    def stream(name):
        entry = entries[name]
        if entry["size"] < u32(data, 56):
            return chain(entry["start"], mini_fat, lambda index: mini_stream[index * mini_size:(index + 1) * mini_size])[:entry["size"]]
        return chain(entry["start"], fat, sector)[:entry["size"]]

    word = stream("WordDocument")
    table = stream("1Table" if u16(word, 10) & 0x0200 else "0Table")
    offset = 32
    count_words = u16(word, offset)
    offset += 2 + 2 * count_words
    count_longs = u16(word, offset)
    long_base = offset + 2
    characters = u32(word, long_base + 3 * 4)
    offset = long_base + 4 * count_longs
    pair_base = offset + 2
    clx_start, clx_length = struct.unpack_from("<II", word, pair_base + 33 * 8)
    clx = table[clx_start:clx_start + clx_length]
    at = 0
    while clx[at] == 1:
        at += 3 + u16(clx, at + 1)
    if clx[at] != 2:
        raise ValueError("Missing text piece table")
    piece_size = u32(clx, at + 1)
    pieces = clx[at + 5:at + 5 + piece_size]
    count = (piece_size - 4) // 12
    positions = struct.unpack_from("<" + "I" * (count + 1), pieces, 0)
    pcd_base = 4 * (count + 1)
    text = []
    for index in range(count):
        start, end = positions[index], min(positions[index + 1], characters)
        if start >= characters:
            break
        file_offset = u32(pieces, pcd_base + 8 * index + 2)
        compressed = bool(file_offset & 0x40000000)
        file_offset &= 0x3FFFFFFF
        if compressed:
            file_offset //= 2
            text.append(word[file_offset:file_offset + end - start].decode("cp1254", errors="replace"))
        else:
            text.append(word[file_offset:file_offset + 2 * (end - start)].decode("utf-16le", errors="replace"))
    result = "".join(text).replace("\r", "\n").replace("\x07", "\t").replace("\x0c", "\n\n")
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    DESTINATION.write_text(result, encoding="utf-8")
    print(f"Extracted {len(result)} characters from {count} text pieces")
    print("Text: thesis/reference/DD-050_extracted.txt")


if __name__ == "__main__":
    main()
