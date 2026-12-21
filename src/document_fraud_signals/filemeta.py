"""Leitura de metadados de arquivo (JPEG/EXIF, PNG, PDF) só com a biblioteca padrão.

Extrai apenas metadados estruturais — marcadores, chunks, tags EXIF de
software/data/equipamento e dicionário de informações do PDF. Não decodifica
pixels e não tenta reconstruir nem alterar documento algum.
"""
from __future__ import annotations

import re
import struct
import zlib
from pathlib import Path

from .engine import _result, analyze_metadata
from datetime import date


def detect_format(data: bytes) -> str | None:
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:5] == b"%PDF-":
        return "pdf"
    return None


def inspect_bytes(data: bytes, filename: str = "") -> dict:
    """Devolve metadados estruturais do arquivo (dict pronto p/ analyze_metadata)."""
    detected = detect_format(data)
    meta: dict = {"detected_format": detected, "size_bytes": len(data),
                  "has_capture_metadata": False, "has_embedded_comment": False}
    if filename and "." in filename:
        meta["declared_format"] = filename.rsplit(".", 1)[-1].lower()
    if detected == "jpeg":
        meta.update(_inspect_jpeg(data))
    elif detected == "png":
        meta.update(_inspect_png(data))
    elif detected == "pdf":
        meta.update(_inspect_pdf(data))
    return meta


def inspect_file(path: str | Path) -> dict:
    p = Path(path)
    return inspect_bytes(p.read_bytes(), p.name)


def analyze_file(path: str | Path, reference_date: date | None = None) -> dict:
    meta = inspect_file(path)
    result = _result({"document_type": None}, analyze_metadata(meta),
                     reference_date or date.today())
    result["arquivo"] = str(path)
    result["metadados"] = meta
    return result


# ---------------------------------------------------------------- JPEG/EXIF
def _inspect_jpeg(data: bytes) -> dict:
    meta: dict = {"markers": []}
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            break
        marker = data[pos + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if marker == 0xDA:  # início dos dados comprimidos
            meta["markers"].append("SOS")
            break
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        segment = data[pos + 4:pos + 2 + length]
        name = {0xE0: "APP0", 0xE1: "APP1", 0xDB: "DQT", 0xC0: "SOF0",
                0xC2: "SOF2", 0xC4: "DHT", 0xFE: "COM"}.get(marker,
                                                             f"FF{marker:02X}")
        meta["markers"].append(name)
        if marker == 0xFE:
            meta["has_embedded_comment"] = True
            meta["comment"] = segment[:200].decode("utf-8", "replace")
        elif marker == 0xE1 and segment[:6] == b"Exif\x00\x00":
            meta["has_capture_metadata"] = True
            meta.update(_parse_exif(segment[6:]))
        elif marker in (0xC0, 0xC2) and len(segment) >= 5:
            meta["height"] = struct.unpack(">H", segment[1:3])[0]
            meta["width"] = struct.unpack(">H", segment[3:5])[0]
        pos += 2 + length
    return meta


def _parse_exif(tiff: bytes) -> dict:
    """Lê tags textuais do IFD0 (Make, Model, Software, DateTime)."""
    out: dict = {}
    try:
        endian = "<" if tiff[:2] == b"II" else ">"
        ifd_offset = struct.unpack(endian + "I", tiff[4:8])[0]
        count = struct.unpack(endian + "H",
                              tiff[ifd_offset:ifd_offset + 2])[0]
        tags = {0x010F: "camera_make", 0x0110: "camera_model",
                0x0131: "software", 0x0132: "modify_date"}
        for i in range(count):
            entry = tiff[ifd_offset + 2 + i * 12: ifd_offset + 14 + i * 12]
            if len(entry) < 12:
                break
            tag, _type, num = struct.unpack(endian + "HHI", entry[:8])
            if tag not in tags:
                continue
            raw = entry[8:12] if num <= 4 else \
                tiff[struct.unpack(endian + "I", entry[8:12])[0]:
                     struct.unpack(endian + "I", entry[8:12])[0] + num]
            text = raw.split(b"\x00")[0].decode("utf-8", "replace").strip()
            if text:
                out[tags[tag]] = text
    except (struct.error, IndexError):
        out["exif_parse_error"] = True
    return out


# ---------------------------------------------------------------------- PNG
def _inspect_png(data: bytes) -> dict:
    meta: dict = {"chunks": [], "text": {}}
    pos = 8
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        chunk_type = data[pos + 4:pos + 8].decode("ascii", "replace")
        chunk = data[pos + 8:pos + 8 + length]
        meta["chunks"].append(chunk_type)
        if chunk_type == "IHDR" and len(chunk) >= 8:
            meta["width"], meta["height"] = struct.unpack(">II", chunk[:8])
        elif chunk_type in ("tEXt", "zTXt", "iTXt"):
            key, _, value = chunk.partition(b"\x00")
            if chunk_type == "zTXt" and value:
                try:
                    value = zlib.decompress(value[1:])
                except zlib.error:
                    value = b""
            meta["text"][key.decode("latin-1")] = \
                value[:200].decode("utf-8", "replace")
            meta["has_capture_metadata"] = True
        elif chunk_type == "tIME" and len(chunk) >= 7:
            year, month, day, hh, mm, ss = struct.unpack(">HBBBBB", chunk[:7])
            meta["modify_date"] = (f"{year:04d}-{month:02d}-{day:02d} "
                                   f"{hh:02d}:{mm:02d}:{ss:02d}")
            meta["has_capture_metadata"] = True
        elif chunk_type == "eXIf":
            meta["has_capture_metadata"] = True
        if chunk_type == "IEND":
            break
        pos += 12 + length
    software = meta["text"].get("Software") or meta["text"].get("software")
    if software:
        meta["software"] = software
    if "Comment" in meta["text"]:
        meta["has_embedded_comment"] = True
    return meta


# ---------------------------------------------------------------------- PDF
def _inspect_pdf(data: bytes) -> dict:
    text = data.decode("latin-1", "replace")
    meta: dict = {}
    for key, field in (("Producer", "producer"), ("Creator", "creator"),
                       ("CreationDate", "create_date"),
                       ("ModDate", "modify_date")):
        match = re.search(r"/" + key + r"\s*\(([^)]*)\)", text)
        if match:
            meta[field] = match.group(1).strip()
            meta["has_capture_metadata"] = True
    for field in ("create_date", "modify_date"):
        if field in meta:  # D:20260101120000-03'00' -> ISO aproximado
            m = re.match(r"D:(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})",
                         meta[field])
            if m:
                meta[field] = (f"{m.group(1)}-{m.group(2)}-{m.group(3)} "
                               f"{m.group(4)}:{m.group(5)}:{m.group(6)}")
    if meta.get("producer"):
        meta["software"] = meta["producer"]
    return meta
