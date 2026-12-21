"""Sinais defensivos e explicáveis de inconsistência documental.

Analisa apenas campos estruturados e metadados já extraídos de um documento
(sintético, nos exemplos). Não analisa imagem, não emite veredito e não
contém nenhuma instrução para produzir ou adulterar documento: cada sinal é
um motivo para um humano olhar de novo, com explicações legítimas possíveis.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime

SUMSUB_2025 = "https://sumsub.com/fraud-report-2025/"
SUMSUB_2024 = "https://sumsub.com/fraud-report-2024/"

# id -> (título, peso, severidade, explicação, explicações legítimas, fonte)
RULES = {
    "data_invalida": ("Data em formato inválido ou inexistente", 15, "alta",
        "Um campo de data não pôde ser interpretado ou não existe no calendário (ex.: 31 de fevereiro).",
        ["Erro de OCR ou de digitação na captura dos campos."],
        "Coerência interna de campos; contexto documental em " + SUMSUB_2025),
    "nascimento_no_futuro": ("Data de nascimento no futuro", 25, "alta",
        "A data de nascimento é posterior à data de referência da análise.",
        ["Erro de OCR/digitação; fuso ou relógio do sistema de captura errado."],
        "Coerência interna de campos"),
    "idade_implausivel": ("Idade implausível (acima de 120 anos)", 20, "alta",
        "A idade calculada a partir da data de nascimento passa de 120 anos.",
        ["Erro de OCR no ano; documento histórico/de arquivo."],
        "Coerência interna de campos"),
    "emissao_antes_do_nascimento": ("Emissão anterior ao nascimento", 25, "alta",
        "A data de emissão é anterior à data de nascimento do titular.",
        ["Troca de campos na captura; erro de OCR."],
        "Coerência interna de campos"),
    "validade_antes_da_emissao": ("Validade anterior ou igual à emissão", 25, "alta",
        "A data de validade não é posterior à data de emissão.",
        ["Troca de campos na captura; erro de OCR."],
        "Coerência interna de campos"),
    "documento_vencido": ("Documento vencido na data de referência", 10, "média",
        "A validade já passou. Documento vencido não é fraude, mas em geral não serve para verificação atual.",
        ["Documento antigo apresentado por engano; renovação em andamento."],
        "Coerência interna de campos"),
    "validade_muito_longa": ("Período de validade incomumente longo", 8, "baixa",
        "O intervalo emissão→validade passa de 15 anos, acima do usual para documentos de identidade (varia por país e tipo).",
        ["Países/tipos com validade longa; documento vitalício para idosos."],
        "Heurística genérica; conferir a regra do emissor"),
    "habilitacao_antes_da_idade_minima": ("Carteira de motorista emitida antes dos 16 anos", 15, "média",
        "A idade do titular na emissão é menor que 16 anos para um documento de habilitação.",
        ["Erro na data de nascimento capturada; categoria especial de habilitação."],
        "Coerência entre tipo de documento e datas"),
    "cpf_digito_verificador_invalido": ("CPF com dígito verificador inválido", 20, "alta",
        "Os dois dígitos verificadores do CPF (algoritmo público módulo 11) não conferem. Isso prova inconsistência do número, não a existência ou inexistência de cadastro.",
        ["Erro de digitação/OCR em um dígito."],
        "Algoritmo público de dígito verificador do CPF (módulo 11)"),
    "cpf_digitos_repetidos": ("CPF com todos os dígitos repetidos", 20, "alta",
        "Sequências como 111.111.111-11 passam na conta, mas são inválidas e típicas de preenchimento fictício.",
        ["Número de teste usado em ambiente de homologação."],
        "Algoritmo público de dígito verificador do CPF (módulo 11)"),
    "mrz_digito_verificador_invalido": ("Dígito verificador da MRZ inválido", 20, "alta",
        "Um dígito verificador da zona de leitura mecânica (MRZ, padrão ICAO Doc 9303, pesos 7-3-1) não confere com o campo correspondente.",
        ["Erro de OCR em um caractere da MRZ."],
        "ICAO Doc 9303 (padrão público de documentos de viagem)"),
    "mrz_diverge_dos_campos": ("MRZ diverge dos campos visuais", 20, "alta",
        "Número do documento, nascimento ou validade lidos na MRZ não batem com os campos estruturados correspondentes.",
        ["Erro de OCR em uma das leituras; campos capturados de documentos diferentes."],
        "ICAO Doc 9303; coerência entre zonas do documento"),
    "nome_diverge_da_mrz": ("Nome diverge do nome na MRZ", 12, "média",
        "O nome estruturado, normalizado (sem acentos/caixa), não corresponde ao nome na MRZ.",
        ["Transliteração, nome social, abreviação ou truncamento na MRZ."],
        "ICAO Doc 9303; coerência entre zonas do documento"),
    "nome_placeholder": ("Nome com padrão de preenchimento fictício", 15, "média",
        "O nome contém marcador típico de exemplo/teste (ex.: TESTE, FULANO, XXX, JOHN DOE).",
        ["Registro de teste em ambiente de homologação."],
        "Padrões de preenchimento"),
    "nome_com_digitos": ("Nome contendo dígitos", 8, "baixa",
        "Nomes civis não costumam conter dígitos; pode indicar campo trocado ou preenchimento automático.",
        ["Erro de OCR (ex.: O lido como 0); campo capturado errado."],
        "Padrões de preenchimento"),
    "numero_sequencial_ou_repetido": ("Número de documento sequencial ou repetido", 12, "média",
        "O número do documento é uma sequência óbvia (123456…) ou repetição de um mesmo dígito.",
        ["Número de teste; coincidência rara em numeração real."],
        "Padrões de preenchimento"),
    "numero_muito_curto": ("Número de documento muito curto", 6, "baixa",
        "O número tem menos de 5 caracteres alfanuméricos, abaixo do usual.",
        ["Captura parcial do campo; numeração antiga/curta do emissor."],
        "Padrões de preenchimento"),
    "nascimento_primeiro_de_janeiro": ("Nascimento em 1º de janeiro (possível data aproximada)", 4, "baixa",
        "1º de janeiro é frequentemente usado quando só o ano de nascimento é conhecido; sinal fraco, isolado não significa nada.",
        ["Aniversário real em 1º de janeiro (cerca de 1 em cada 365 pessoas)."],
        "Padrões de preenchimento"),
    "software_editor_nos_metadados": ("Metadados indicam software de edição de imagem", 12, "média",
        "O campo Software/Producer dos metadados cita um editor de imagem/PDF, ou seja, o arquivo passou por edição depois da captura.",
        ["Recorte, compressão ou conversão legítima antes do envio; digitalização via software que grava o próprio nome."],
        "Metadados de arquivo (EXIF/PNG/PDF); contexto em " + SUMSUB_2025),
    "metadados_ausentes": ("Arquivo sem metadados de captura", 5, "baixa",
        "Nenhum metadado de captura (EXIF ou equivalente) foi encontrado; pode indicar remoção de metadados ou captura por canal que não os grava.",
        ["Mensageiros e redes sociais removem metadados rotineiramente; captura de tela."],
        "Metadados de arquivo (EXIF/PNG/PDF)"),
    "metadados_datas_incoerentes": ("Datas dos metadados incoerentes entre si", 12, "média",
        "Modificação anterior à criação, ou captura (EXIF) posterior à modificação do arquivo.",
        ["Relógio do dispositivo errado; cópia/conversão que reescreve datas."],
        "Metadados de arquivo (EXIF/PNG/PDF)"),
    "resolucao_baixa": ("Resolução baixa para leitura confiável", 5, "baixa",
        "Largura menor que 600 px tende a degradar OCR e inspeção visual; é sinal de qualidade, não de fraude.",
        ["Foto distante, compressão do canal de envio."],
        "Qualidade de captura"),
    "formato_diverge_da_extensao": ("Formato real diverge da extensão do arquivo", 10, "média",
        "A assinatura binária do arquivo (JPEG/PNG/PDF) não corresponde à extensão declarada.",
        ["Renomeação manual; conversão sem trocar a extensão."],
        "Metadados/assinatura de arquivo"),
    "comentario_embutido_no_arquivo": ("Comentário de texto embutido no arquivo", 6, "baixa",
        "O arquivo carrega segmento/chunk de comentário livre, incomum em captura direta de câmera.",
        ["Anotação legítima de sistema de digitalização."],
        "Metadados de arquivo (JPEG/PNG)"),
}

PLACEHOLDERS = ("TESTE", "FULANO", "BELTRANO", "SICRANO", "XXX", "JOHN DOE",
                "JANE DOE", "EXEMPLO", "LOREM", "SEM NOME", "NAO INFORMADO")
EDITORS = ("photoshop", "gimp", "illustrator", "canva", "picsart", "snapseed",
           "lightroom", "paint.net", "affinity", "coreldraw", "pdf editor",
           "ilovepdf", "smallpdf", "sejda", "nitro", "foxit pdf editor")


def _signal(rule_id: str, evidence: str) -> dict:
    title, weight, severity, explanation, legit, source = RULES[rule_id]
    return {"id": rule_id, "titulo": title, "peso": weight,
            "severidade": severity, "evidencia": evidence,
            "explicacao": explanation,
            "explicacoes_legitimas_possiveis": legit, "fonte": source}


def mask(value: str) -> str:
    """Mascara identificador para a evidência não repetir o número inteiro."""
    v = re.sub(r"\s+", "", str(value))
    if len(v) <= 4:
        return "***"
    return v[:2] + "***" + v[-2:]


def parse_date(value):
    """Aceita YYYY-MM-DD ou DD/MM/YYYY; devolve date ou None."""
    if value is None:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def cpf_check_digits_valid(cpf: str) -> bool:
    """Valida os dígitos verificadores públicos (módulo 11) de um CPF."""
    digits = re.sub(r"\D", "", str(cpf))
    if len(digits) != 11 or digits == digits[0] * 11:
        return False
    for size in (9, 10):
        total = sum(int(digits[i]) * (size + 1 - i) for i in range(size))
        rest = (total * 10) % 11
        expected = 0 if rest == 10 else rest
        if expected != int(digits[size]):
            return False
    return True


def mrz_check_digit(field: str) -> int:
    """Dígito verificador ICAO Doc 9303 (pesos 7-3-1) de um campo da MRZ."""
    total = 0
    for i, char in enumerate(str(field).upper()):
        if char.isdigit():
            value = int(char)
        elif "A" <= char <= "Z":
            value = ord(char) - 55
        elif char == "<":
            value = 0
        else:
            raise ValueError(f"caractere inválido na MRZ: {char!r}")
        total += value * (7, 3, 1)[i % 3]
    return total % 10


def _normalize_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^A-Z]", "", text.upper())


def _age_on(born: date, on: date) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def analyze(record: dict, reference_date: date | None = None) -> dict:
    """Analisa um registro estruturado e devolve score de revisão + sinais.

    `record` segue o formato dos exemplos em examples/. Campos ausentes
    simplesmente não geram sinal (ausência de campo não é inconsistência).
    """
    ref = reference_date or date.today()
    fields = record.get("fields", {}) or {}
    metadata = record.get("metadata", {}) or {}
    mrz = record.get("mrz", {}) or {}
    signals: list[dict] = []

    dates = {}
    for key in ("date_of_birth", "issue_date", "expiry_date"):
        raw = fields.get(key)
        if raw:
            parsed = parse_date(raw)
            if parsed is None:
                signals.append(_signal("data_invalida", f"{key}={raw!r}"))
            dates[key] = parsed
    born, issued, expiry = (dates.get("date_of_birth"), dates.get("issue_date"),
                            dates.get("expiry_date"))

    if born:
        if born > ref:
            signals.append(_signal("nascimento_no_futuro",
                                   f"nascimento {born} > referência {ref}"))
        elif _age_on(born, ref) > 120:
            signals.append(_signal("idade_implausivel",
                                   f"idade calculada {_age_on(born, ref)} anos"))
        if born.month == 1 and born.day == 1:
            signals.append(_signal("nascimento_primeiro_de_janeiro",
                                   f"nascimento {born}"))
    if born and issued and issued < born:
        signals.append(_signal("emissao_antes_do_nascimento",
                               f"emissão {issued} < nascimento {born}"))
    if issued and expiry and expiry <= issued:
        signals.append(_signal("validade_antes_da_emissao",
                               f"validade {expiry} <= emissão {issued}"))
    if expiry and expiry < ref:
        signals.append(_signal("documento_vencido",
                               f"validade {expiry} < referência {ref}"))
    if issued and expiry and (expiry - issued).days > 15 * 366:
        signals.append(_signal("validade_muito_longa",
                               f"{issued} → {expiry} "
                               f"({(expiry - issued).days // 365} anos)"))
    doc_type = str(record.get("document_type", "")).lower()
    if born and issued and doc_type in ("drivers_license", "cnh", "habilitacao"):
        if _age_on(born, issued) < 16:
            signals.append(_signal(
                "habilitacao_antes_da_idade_minima",
                f"idade na emissão: {_age_on(born, issued)} anos"))

    cpf = fields.get("cpf")
    if cpf:
        digits = re.sub(r"\D", "", str(cpf))
        if len(digits) == 11 and digits == digits[0] * 11:
            signals.append(_signal("cpf_digitos_repetidos", mask(cpf)))
        elif not cpf_check_digits_valid(str(cpf)):
            signals.append(_signal("cpf_digito_verificador_invalido", mask(cpf)))

    name = fields.get("full_name")
    if name:
        upper = _normalize_name(name)
        if any(p.replace(" ", "") in upper for p in PLACEHOLDERS):
            signals.append(_signal("nome_placeholder", f"nome={name!r}"))
        if any(c.isdigit() for c in str(name)):
            signals.append(_signal("nome_com_digitos", f"nome={name!r}"))

    number = fields.get("document_number")
    if number:
        alnum = re.sub(r"[^A-Za-z0-9]", "", str(number)).upper()
        if len(alnum) < 5:
            signals.append(_signal("numero_muito_curto", mask(number)))
        elif len(set(alnum)) == 1 or alnum in (
                "0123456789", "123456789", "12345678", "1234567", "123456",
                "987654321", "98765432"):
            signals.append(_signal("numero_sequencial_ou_repetido", mask(number)))

    # MRZ: dígitos verificadores e coerência com os campos visuais.
    mrz_checks = (("document_number", "document_number_check"),
                  ("date_of_birth_yymmdd", "date_of_birth_check"),
                  ("expiry_yymmdd", "expiry_check"))
    for field_key, check_key in mrz_checks:
        value, check = mrz.get(field_key), mrz.get(check_key)
        if value is not None and check is not None:
            try:
                if mrz_check_digit(str(value)) != int(check):
                    signals.append(_signal(
                        "mrz_digito_verificador_invalido",
                        f"campo {field_key}={mask(value)} dígito={check}"))
            except (ValueError, TypeError):
                signals.append(_signal(
                    "mrz_digito_verificador_invalido",
                    f"campo {field_key} com caractere inválido"))
    divergences = []
    if mrz.get("document_number") and number:
        if re.sub(r"[^A-Z0-9]", "", str(mrz["document_number"]).upper()) != \
                re.sub(r"[^A-Z0-9]", "", str(number).upper()):
            divergences.append("número do documento")
    for mrz_key, parsed, label in (
            ("date_of_birth_yymmdd", born, "nascimento"),
            ("expiry_yymmdd", expiry, "validade")):
        if mrz.get(mrz_key) and parsed:
            if str(mrz[mrz_key]) != parsed.strftime("%y%m%d"):
                divergences.append(label)
    if divergences:
        signals.append(_signal("mrz_diverge_dos_campos",
                               "diverge em: " + ", ".join(divergences)))
    if mrz.get("name") and name:
        # MRZ traz SOBRENOME<<NOME; compara o conjunto de partes do nome.
        def _parts(text):
            plain = unicodedata.normalize("NFKD", str(text))
            plain = "".join(c for c in plain
                            if not unicodedata.combining(c)).upper()
            return sorted(p for p in re.split(r"[^A-Z]+", plain) if p)
        if _parts(mrz["name"]) != _parts(name):
            signals.append(_signal("nome_diverge_da_mrz",
                                   f"campo={name!r} mrz={mrz['name']!r}"))

    signals.extend(analyze_metadata(metadata))
    return _result(record, signals, ref)


def analyze_metadata(metadata: dict) -> list[dict]:
    """Sinais a partir de metadados já extraídos (dict simples)."""
    signals: list[dict] = []
    if not metadata:
        return signals
    software = str(metadata.get("software") or metadata.get("producer") or "")
    if software and any(e in software.lower() for e in EDITORS):
        signals.append(_signal("software_editor_nos_metadados",
                               f"software={software!r}"))
    if metadata.get("has_capture_metadata") is False:
        signals.append(_signal("metadados_ausentes",
                               "sem EXIF/metadados de captura"))
    created = _parse_datetime(metadata.get("create_date"))
    modified = _parse_datetime(metadata.get("modify_date"))
    captured = _parse_datetime(metadata.get("exif_datetime_original"))
    if created and modified and modified < created:
        signals.append(_signal("metadados_datas_incoerentes",
                               f"modificação {modified} < criação {created}"))
    elif captured and modified and captured > modified:
        signals.append(_signal("metadados_datas_incoerentes",
                               f"captura EXIF {captured} > modificação {modified}"))
    width = metadata.get("width")
    if isinstance(width, (int, float)) and 0 < width < 600:
        signals.append(_signal("resolucao_baixa", f"largura={int(width)}px"))
    declared = str(metadata.get("declared_format") or "").lower().lstrip(".")
    detected = str(metadata.get("detected_format") or "").lower().lstrip(".")
    if declared and detected and declared.replace("jpg", "jpeg") != \
            detected.replace("jpg", "jpeg"):
        signals.append(_signal("formato_diverge_da_extensao",
                               f"declarado={declared} detectado={detected}"))
    if metadata.get("has_embedded_comment"):
        signals.append(_signal("comentario_embutido_no_arquivo",
                               "segmento/chunk de comentário presente"))
    return signals


def _parse_datetime(value):
    if not value:
        return None
    text = str(value).strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d %H:%M:%S",
                "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    return None


def _result(record: dict, signals: list[dict], ref: date) -> dict:
    score = min(100, sum(s["peso"] for s in signals))
    if score >= 50:
        band, recommendation = "alto", "revisão humana prioritária antes de qualquer decisão"
    elif score >= 25:
        band, recommendation = "moderado", "revisão humana recomendada"
    elif score > 0:
        band, recommendation = "baixo", "revisão de rotina; sinais fracos ou isolados"
    else:
        band, recommendation = "sem sinais", "nenhuma inconsistência encontrada nestas verificações"
    return {
        "document_type": record.get("document_type"),
        "reference_date": ref.isoformat(),
        "score_revisao": score,
        "faixa": band,
        "recomendacao": recommendation,
        "sinais": sorted(signals, key=lambda s: -s["peso"]),
        "aviso": ("Score de revisão, não veredito: sinal não é prova de fraude "
                  "e ausência de sinal não prova autenticidade. Decisão sobre "
                  "documento real exige revisão humana e fontes oficiais."),
    }
