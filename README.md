# Document Fraud Signals — sinais de fraude documental para revisão humana

Analisador **defensivo e explicável** de inconsistências em documentos de
identidade, a partir de **campos estruturados** (nome, datas, número, CPF,
MRZ) e de **metadados de arquivo** (EXIF de JPEG, chunks de PNG, informações
de PDF). Ele devolve um **score de revisão de 0 a 100** e a explicação sinal
a sinal — evidência, por que importa, explicações legítimas possíveis e
fonte. Score alto significa "um humano precisa olhar", nunca "é fraude".

> **English summary:** Defensive, explainable document-inconsistency signal
> analysis for identity documents, from structured fields (dates, document
> number, Brazilian CPF check digits, ICAO Doc 9303 MRZ check digits and
> MRZ-vs-visual coherence, placeholder patterns) and file metadata (JPEG
> EXIF, PNG text chunks, PDF info dictionary — standard library only, no
> image decoding). Output is a 0–100 human-review score with a signal-by-
> signal explanation including legitimate alternative explanations.
> Synthetic examples only; a signal is not proof of fraud and the absence
> of signals does not prove authenticity. No forgery tooling, no verdicts.

## O contexto: o que as fontes públicas mostram

A Sumsub é uma empresa de verificação de identidade: quando um aplicativo
pede foto do documento e selfie para abrir uma conta, é uma empresa como ela
que confere o documento. Como faz milhões de verificações, ela publica
relatórios anuais sobre como os ataques acontecem. Dois dados desses
relatórios motivam este projeto (números da base de verificações da própria
Sumsub — não são estatísticas nacionais nem do mercado inteiro):

- **Documento forjado é o ataque clássico.** No Identity Fraud Report 2024,
  documentos forjados responderam por **50% das tentativas** de fraude de
  identidade analisadas.
  ([sumsub.com/fraud-report-2024](https://sumsub.com/fraud-report-2024/))
- **A carteira de identidade é o alvo principal, e a IA entrou no jogo.**
  No relatório 2025–2026, carteiras de identidade foram **72% dos
  documentos forjados** (passaporte 13%, carteira de motorista 10%), e a
  forja documental assistida por IA saiu de **0% para 2% dos documentos
  falsos** em um ano.
  ([sumsub.com/fraud-report-2025](https://sumsub.com/fraud-report-2025/))

A síntese completa das fontes, com método e ressalvas, está em
[docs/fontes-e-metodo.md](docs/fontes-e-metodo.md).

## O que este repositório faz com isso

Transforma a pergunta "este documento merece uma segunda olhada?" em
verificações transparentes e auditáveis, em duas frentes:

1. **Campos estruturados** — coerência de datas (emissão antes do
   nascimento, validade antes da emissão, documento vencido, validade
   incomumente longa, habilitação emitida antes dos 16 anos), dígito
   verificador quando o algoritmo é público (CPF, módulo 11; MRZ do padrão
   ICAO Doc 9303, pesos 7-3-1), coerência entre a MRZ e os campos visuais
   (número, nascimento, validade, nome) e padrões de preenchimento fictício
   (nome placeholder, número sequencial/repetido, nascimento em 1º de
   janeiro como possível data aproximada).
2. **Metadados de arquivo** — leitura estrutural, só com a biblioteca
   padrão do Python, de JPEG (marcadores e tags EXIF de
   software/equipamento/data), PNG (chunks de texto, dimensões, data) e PDF
   (Producer/Creator e datas), gerando sinais como "arquivo passou por
   editor de imagem", "sem metadados de captura", "datas dos metadados
   incoerentes", "formato real diverge da extensão" e "resolução baixa
   para leitura confiável".

Cada sinal tem peso, severidade, evidência (identificadores mascarados),
explicação e **explicações legítimas possíveis** — porque OCR erra, mensageiro
remove EXIF e recorte legítimo grava nome de editor. O relatório final é uma
fila de revisão para um humano, não um veredito automático.

## Limites (leia antes de usar)

- **Sinal não é prova.** Nenhuma verificação aqui prova fraude, e passar em
  todas não prova autenticidade. Documento bem forjado pode não disparar
  sinal nenhum; documento legítimo mal fotografado pode disparar vários.
- **Sem promessa de detecção.** Pesos são heurísticas de triagem, não
  probabilidades calibradas. Uso real exige validação com dados próprios,
  revisão humana e, quando cabível, consulta a fontes oficiais.
- **Não analisa a imagem.** Não há OCR, comparação facial, análise de
  pixels, fontes ou layout. A entrada são campos já extraídos e metadados
  estruturais do arquivo.
- **Só dados sintéticos nos exemplos.** Os registros de `examples/` são
  inventados (país fictício UTO, nome sintético, CPF repetido). Não coloque
  documento real de terceiros neste repositório.
- **Ângulo exclusivamente defensivo.** Não há — e não haverá — ferramenta
  ou instrução para forjar documento, gerar número válido para uso
  indevido ou burlar verificação. Os dígitos verificadores implementados
  são algoritmos públicos usados apenas para **validar** consistência.

## Uso

Requer Python 3.10+; nenhuma dependência externa.

```bash
# analisar um registro estruturado (JSON)
PYTHONPATH=src python3 -m document_fraud_signals analyze \
  examples/documento-sintetico-com-sinais.json --reference-date 2026-12-21

# mesmo, em JSON
PYTHONPATH=src python3 -m document_fraud_signals analyze \
  examples/documento-sintetico-sem-sinais.json \
  --reference-date 2026-12-21 --format json

# inspecionar só os metadados de um arquivo JPEG/PNG/PDF
PYTHONPATH=src python3 -m document_fraud_signals inspect-file foto.jpg
```

O formato de entrada é o dos arquivos em `examples/`: `document_type`,
`fields` (`full_name`, `date_of_birth`, `issue_date`, `expiry_date`,
`document_number`, `cpf` opcional; datas em `YYYY-MM-DD` ou `DD/MM/YYYY`),
`mrz` opcional (campos e dígitos verificadores) e `metadata` opcional
(metadados já extraídos). Campos ausentes não geram sinal.

Como biblioteca:

```python
from datetime import date
from document_fraud_signals import analyze, analyze_file

result = analyze(record, reference_date=date(2026, 12, 21))
print(result["score_revisao"], result["faixa"], result["recomendacao"])
```

## Testes

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

18 testes (unittest, biblioteca padrão) cobrindo dígitos verificadores
(inclusive o exemplo público do ICAO Doc 9303), coerência de datas/MRZ,
mascaramento de evidência, leitura de metadados JPEG/PNG/PDF gerados
sinteticamente nos próprios testes e a CLI.

## Glossário

- **KYC** (*Know Your Customer*): verificação de identidade de cliente na
  abertura de conta ou contratação.
- **MRZ** (*Machine Readable Zone*): as linhas de caracteres `<<<<` no
  documento, padronizadas pelo ICAO Doc 9303, que repetem os dados
  principais com dígitos verificadores.
- **Dígito verificador:** dígito calculado dos demais por algoritmo público
  (CPF: módulo 11; MRZ: pesos 7-3-1) para detectar erro de leitura/digitação.
  Conferir não prova que o número exista ou pertença a alguém.
- **EXIF:** metadados gravados na foto pela câmera (equipamento, software,
  data). Editores costumam reescrevê-los; mensageiros costumam removê-los.
- **Score de revisão:** soma capada dos pesos dos sinais disparados; ordena
  uma fila de revisão humana. Não é probabilidade de fraude.
- **Dado sintético:** dado inventado para teste, sem corresponder a pessoa
  ou documento real.

## Fontes

- Sumsub, *Identity Fraud Report 2025–2026* —
  https://sumsub.com/fraud-report-2025/
- Sumsub, *Identity Fraud Report 2024* —
  https://sumsub.com/fraud-report-2024/
- Sumsub, guias e relatórios (índice) —
  https://sumsub.com/blog/guides-reports/
- ICAO Doc 9303, *Machine Readable Travel Documents* (padrão público da
  MRZ e de seus dígitos verificadores).
- Algoritmo público de dígitos verificadores do CPF (módulo 11).

Fatos e números são citados com atribuição; nenhum texto, gráfico ou imagem
das fontes foi copiado. Detalhes em
[docs/fontes-e-metodo.md](docs/fontes-e-metodo.md).

## Licença

MIT — ver [LICENSE](LICENSE). Copyright (c) 2026 Tatei Tavaristch.
