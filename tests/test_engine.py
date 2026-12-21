import json
import unittest
from datetime import date
from pathlib import Path

from document_fraud_signals import (analyze, cpf_check_digits_valid,
                                   mrz_check_digit)

REF = date(2026, 12, 21)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def ids(result):
    return {s["id"] for s in result["sinais"]}


class TestCheckDigits(unittest.TestCase):
    def test_cpf_valid_example(self):
        # Número clássico de exemplo da literatura pública do algoritmo.
        self.assertTrue(cpf_check_digits_valid("111.444.777-35"))

    def test_cpf_invalid_and_repeated(self):
        self.assertFalse(cpf_check_digits_valid("111.444.777-36"))
        self.assertFalse(cpf_check_digits_valid("111.111.111-11"))
        self.assertFalse(cpf_check_digits_valid("123"))

    def test_mrz_check_digit_icao_example(self):
        # Exemplo público do ICAO Doc 9303: 520727 -> dígito 3.
        self.assertEqual(mrz_check_digit("520727"), 3)
        self.assertEqual(mrz_check_digit("L898902C<"), 3)

    def test_mrz_invalid_char(self):
        with self.assertRaises(ValueError):
            mrz_check_digit("12*45")


class TestAnalyze(unittest.TestCase):
    def test_clean_synthetic_example_has_no_signals(self):
        record = json.loads((EXAMPLES /
                             "documento-sintetico-sem-sinais.json")
                            .read_text(encoding="utf-8"))
        result = analyze(record, REF)
        self.assertEqual(result["score_revisao"], 0)
        self.assertEqual(result["sinais"], [])

    def test_loaded_synthetic_example_scores_high(self):
        record = json.loads((EXAMPLES /
                             "documento-sintetico-com-sinais.json")
                            .read_text(encoding="utf-8"))
        result = analyze(record, REF)
        self.assertGreaterEqual(result["score_revisao"], 50)
        self.assertEqual(result["faixa"], "alto")
        for expected in ("validade_antes_da_emissao", "documento_vencido",
                         "cpf_digitos_repetidos", "nome_placeholder",
                         "numero_sequencial_ou_repetido",
                         "mrz_diverge_dos_campos", "nome_diverge_da_mrz",
                         "software_editor_nos_metadados",
                         "formato_diverge_da_extensao"):
            self.assertIn(expected, ids(result))

    def test_every_signal_is_explained(self):
        record = {"fields": {"date_of_birth": "2999-01-01",
                             "issue_date": "2020-02-31"}}
        result = analyze(record, REF)
        self.assertTrue(result["sinais"])
        for signal in result["sinais"]:
            self.assertTrue(signal["explicacao"])
            self.assertTrue(signal["explicacoes_legitimas_possiveis"])
            self.assertTrue(signal["fonte"])
            self.assertGreater(signal["peso"], 0)

    def test_date_coherence_signals(self):
        record = {"fields": {"date_of_birth": "1990-05-17",
                             "issue_date": "1980-01-01",
                             "expiry_date": "2040-01-01"}}
        found = ids(analyze(record, REF))
        self.assertIn("emissao_antes_do_nascimento", found)
        self.assertIn("validade_muito_longa", found)

    def test_br_date_format_and_masking(self):
        record = {"fields": {"date_of_birth": "17/05/1990",
                             "cpf": "111.444.777-36"}}
        result = analyze(record, REF)
        self.assertIn("cpf_digito_verificador_invalido", ids(result))
        evidence = result["sinais"][0]["evidencia"]
        self.assertNotIn("444", evidence)  # número mascarado na evidência

    def test_empty_record_is_quiet_but_not_a_verdict(self):
        result = analyze({}, REF)
        self.assertEqual(result["score_revisao"], 0)
        self.assertIn("não prova autenticidade", result["aviso"])


if __name__ == "__main__":
    unittest.main()
