import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from document_fraud_signals.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_analyze_markdown(self):
        code, out, _ = self.run_cli(
            ["analyze",
             str(EXAMPLES / "documento-sintetico-com-sinais.json"),
             "--reference-date", "2026-12-21"])
        self.assertEqual(code, 0)
        self.assertIn("Score de revisão", out)
        self.assertIn("Explicações legítimas possíveis", out)

    def test_analyze_json_clean_example(self):
        code, out, _ = self.run_cli(
            ["analyze",
             str(EXAMPLES / "documento-sintetico-sem-sinais.json"),
             "--reference-date", "2026-12-21", "--format", "json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["score_revisao"], 0)

    def test_inspect_file_png_named_jpg(self):
        try:
            from test_filemeta import make_png
        except ImportError:  # execução a partir da raiz do repositório
            from tests.test_filemeta import make_png
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "documento.jpg"
            path.write_bytes(make_png())
            code, out, _ = self.run_cli(
                ["inspect-file", str(path), "--format", "json"])
        self.assertEqual(code, 0)
        result = json.loads(out)
        found = {s["id"] for s in result["sinais"]}
        self.assertIn("formato_diverge_da_extensao", found)
        self.assertIn("software_editor_nos_metadados", found)

    def test_missing_file_returns_2(self):
        code, _, err = self.run_cli(["analyze", "/nao/existe.json"])
        self.assertEqual(code, 2)
        self.assertIn("erro", err)


if __name__ == "__main__":
    unittest.main()
