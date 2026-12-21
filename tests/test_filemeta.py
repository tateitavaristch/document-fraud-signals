import struct
import unittest
import zlib

from document_fraud_signals.filemeta import detect_format, inspect_bytes


def make_png(software=b"Adobe Photoshop 25.0", width=400, height=250):
    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload +
                struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    text = b"Software\x00" + software
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"tEXt", text) + chunk(b"IEND", b""))


def make_jpeg_with_exif(software=b"GIMP 2.10\x00"):
    # TIFF little-endian mínimo: IFD0 com uma tag Software (0x0131).
    header = b"II*\x00\x08\x00\x00\x00"
    entry = struct.pack("<HHI", 0x0131, 2, len(software)) + \
        struct.pack("<I", 8 + 2 + 12 + 4)
    ifd = struct.pack("<H", 1) + entry + struct.pack("<I", 0)
    tiff = header + ifd + software
    app1 = b"Exif\x00\x00" + tiff
    sof = bytes([8]) + struct.pack(">HH", 1000, 1600) + bytes([1, 1, 0x11, 0])
    return (b"\xff\xd8" +
            b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1 +
            b"\xff\xc0" + struct.pack(">H", len(sof) + 2) + sof +
            b"\xff\xda")


class TestFileMeta(unittest.TestCase):
    def test_detect_format_by_signature(self):
        self.assertEqual(detect_format(make_png()), "png")
        self.assertEqual(detect_format(make_jpeg_with_exif()), "jpeg")
        self.assertEqual(detect_format(b"%PDF-1.7\n"), "pdf")
        self.assertIsNone(detect_format(b"hello"))

    def test_png_software_and_dimensions(self):
        meta = inspect_bytes(make_png(), "documento.jpg")
        self.assertEqual(meta["detected_format"], "png")
        self.assertEqual(meta["declared_format"], "jpg")
        self.assertEqual(meta["width"], 400)
        self.assertIn("Photoshop", meta["software"])
        self.assertTrue(meta["has_capture_metadata"])

    def test_jpeg_exif_software_and_dimensions(self):
        meta = inspect_bytes(make_jpeg_with_exif(), "documento.jpg")
        self.assertTrue(meta["has_capture_metadata"])
        self.assertEqual(meta["software"], "GIMP 2.10")
        self.assertEqual((meta["width"], meta["height"]), (1600, 1000))

    def test_pdf_producer_and_dates(self):
        pdf = (b"%PDF-1.7\n1 0 obj<</Producer (iLovePDF)/Creator (Teste)"
               b"/CreationDate (D:20261220120000-03'00')"
               b"/ModDate (D:20261219120000-03'00')>>endobj\n%%EOF")
        meta = inspect_bytes(pdf, "documento.pdf")
        self.assertEqual(meta["producer"], "iLovePDF")
        self.assertEqual(meta["create_date"], "2026-12-20 12:00:00")
        self.assertEqual(meta["modify_date"], "2026-12-19 12:00:00")


if __name__ == "__main__":
    unittest.main()
