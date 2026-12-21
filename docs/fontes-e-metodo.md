# Fontes e método

## Fontes públicas utilizadas

| Fonte | URL | O que foi usado |
|---|---|---|
| Sumsub — Identity Fraud Report 2025–2026 | https://sumsub.com/fraud-report-2025/ | Carteira de identidade = 72% dos documentos forjados (passaporte 13%, carteira de motorista 10%); forja assistida por IA de 0% para 2% dos documentos falsos; taxa global de fraude de identidade de 2,2% das verificações em 2025. |
| Sumsub — Identity Fraud Report 2024 | https://sumsub.com/fraud-report-2024/ | Documentos forjados = 50% das tentativas de fraude de identidade analisadas. |
| Sumsub — guias e relatórios (índice) | https://sumsub.com/blog/guides-reports/ | Contexto geral de KYC/AML e tipologias documentais. |
| ICAO Doc 9303 — Machine Readable Travel Documents | (padrão público internacional) | Estrutura da MRZ e algoritmo do dígito verificador (pesos 7-3-1, letras A=10…Z=35, `<`=0), incluindo o exemplo público 520727 → 3 usado nos testes. |
| Algoritmo de dígitos verificadores do CPF | (algoritmo público, módulo 11) | Validação matemática dos dois dígitos verificadores e rejeição de sequências repetidas. |

Regras de uso: só números de páginas públicas oficiais, sempre com
atribuição e ano; nenhum relatório atrás de cadastro foi baixado; nenhum
texto, gráfico, imagem ou layout das fontes foi copiado. Os dados da Sumsub
descrevem a base de verificações da própria empresa — milhões de
verificações e milhões de tentativas de fraude analisadas — e **não** são
estatísticas nacionais nem do mercado inteiro.

## Método

1. **Entrada estruturada.** O programa não lê a imagem do documento: recebe
   campos já extraídos (por OCR ou digitação, fora deste projeto) e/ou
   metadados estruturais do arquivo. Isso mantém o escopo auditável e evita
   qualquer promessa de "detectar documento falso pela foto".
2. **Regras transparentes.** Cada verificação é uma regra nomeada em
   `src/document_fraud_signals/engine.py` (`RULES`), com peso, severidade,
   explicação, explicações legítimas possíveis e fonte/base. Não há modelo
   estatístico nem caixa-preta.
3. **Score de revisão.** A soma dos pesos (teto 100) ordena prioridade de
   revisão humana: 0 = sem sinais; 1–24 = baixo; 25–49 = moderado;
   50+ = alto. Não é probabilidade de fraude e não foi calibrado em dados
   reais — calibrar exigiria dados rotulados que este projeto, por desenho,
   não coleta.
4. **Metadados sem decodificar imagem.** JPEG, PNG e PDF são lidos pela
   estrutura (marcadores, chunks, dicionário de informações) usando só a
   biblioteca padrão. Nenhum pixel é decodificado e nenhum arquivo é
   alterado.
5. **Privacidade por desenho.** Evidências mascaram identificadores
   (primeiros e últimos 2 caracteres). Exemplos e testes usam apenas dados
   sintéticos; os arquivos JPEG/PNG dos testes são gerados byte a byte no
   próprio teste.

## Limites conhecidos

- **Falso positivo é esperado:** OCR troca dígitos (dígito verificador
  falha), mensageiros removem EXIF, recortes legítimos gravam nome de
  editor, datas de nascimento em 1º de janeiro existem. Por isso cada sinal
  carrega explicações legítimas possíveis.
- **Falso negativo é esperado:** forja competente tende a ser internamente
  coerente e a limpar metadados. Ausência de sinal não prova autenticidade.
- **Regras genéricas:** validade máxima, idade mínima de habilitação e
  formatos variam por país, emissor e época. As heurísticas aqui são
  pontos de partida para revisão, não normas.
- **Dígito verificador só prova consistência matemática:** número que
  confere pode nunca ter sido emitido ou pertencer a outra pessoa; número
  que não confere pode ser só erro de digitação.
