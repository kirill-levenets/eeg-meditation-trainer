"""What a TrueType font draws: the glyph each character maps to in its cmap (a character it lacks renders as an empty
box, tofu), and the glyphs' names in its post table."""
import pathlib
import struct

_MAC_GLYPHS = 258  # a version 2.0 post table's first indices are the standard Macintosh glyphs, unnamed in the table


def _format4(data: bytes, at: int) -> dict[int, int]:
    segs = struct.unpack_from(">H", data, at + 6)[0] // 2
    ends_at = at + 14
    starts_at = ends_at + 2 * segs + 2
    deltas_at = starts_at + 2 * segs
    offsets_at = deltas_at + 2 * segs
    glyphs = {}
    for i in range(segs):
        end, start = struct.unpack_from(">H", data, ends_at + 2 * i)[0], struct.unpack_from(">H", data, starts_at + 2 * i)[0]
        delta = struct.unpack_from(">h", data, deltas_at + 2 * i)[0]
        offset = struct.unpack_from(">H", data, offsets_at + 2 * i)[0]
        for c in range(start, end + 1):
            if offset == 0:
                glyph = (c + delta) & 0xFFFF
            else:
                glyph = struct.unpack_from(">H", data, offsets_at + 2 * i + offset + 2 * (c - start))[0]
                glyph = (glyph + delta) & 0xFFFF if glyph else 0
            if glyph:  # glyph 0 is the missing-glyph box
                glyphs[c] = glyph
    return glyphs


def _format12(data: bytes, at: int) -> dict[int, int]:
    glyphs = {}
    for i in range(struct.unpack_from(">I", data, at + 12)[0]):
        start, end, glyph = struct.unpack_from(">III", data, at + 16 + 12 * i)
        glyphs.update((c, glyph + c - start) for c in range(start, end + 1) if glyph + c - start)
    return glyphs


def _tables(data: bytes) -> dict[bytes, int]:
    return {data[12 + 16 * i:16 + 16 * i]: struct.unpack_from(">I", data, 20 + 16 * i)[0]
            for i in range(struct.unpack_from(">H", data, 4)[0])}


def _cmap(data: bytes) -> dict[int, int]:
    cmap = _tables(data)[b"cmap"]
    glyphs: dict[int, int] = {}
    for i in range(struct.unpack_from(">H", data, cmap + 2)[0]):
        platform, encoding, offset = struct.unpack_from(">HHI", data, cmap + 4 + 8 * i)
        fmt = struct.unpack_from(">H", data, cmap + offset)[0]
        if fmt == 4 and (platform, encoding) in ((3, 1), (0, 3)):
            glyphs |= _format4(data, cmap + offset)
        elif fmt == 12 and (platform, encoding) in ((3, 10), (0, 4)):
            glyphs |= _format12(data, cmap + offset)
    return glyphs


def _post_names(data: bytes) -> dict[int, str]:
    post = _tables(data)[b"post"]
    if struct.unpack_from(">I", data, post)[0] != 0x00020000:
        raise ValueError("the font's post table is not version 2.0: it names no glyphs")
    count = struct.unpack_from(">H", data, post + 32)[0]
    indices = struct.unpack_from(f">{count}H", data, post + 34)
    strings, at = [], post + 34 + 2 * count
    while len(strings) < max(indices) - _MAC_GLYPHS + 1:
        strings.append(data[at + 1:at + 1 + data[at]].decode("ascii"))
        at += 1 + data[at]
    return {glyph: strings[index - _MAC_GLYPHS] for glyph, index in enumerate(indices) if index >= _MAC_GLYPHS}


def font_codepoints(path: pathlib.Path) -> set[int]:
    return set(_cmap(path.read_bytes()))


def glyph_names(path: pathlib.Path) -> dict[int, str]:
    """Each character the font draws with a glyph named in its post table (Material Design Icons: the icon's name)."""
    data = path.read_bytes()
    names = _post_names(data)
    return {c: names[glyph] for c, glyph in _cmap(data).items() if glyph in names}
