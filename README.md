# Arrecadação tributária municipal da Paraíba: modelo, pipeline e site

Projeto Integrador III · Tecnologia em Ciência de Dados · UEPB · Equipe 3 (Chrystian, Bruno e Fábio)

Previsão da receita tributária própria dos 223 municípios paraibanos, em reais de 2025, com um site público para consulta por município.

**Site:** `docs/dashboard.html` (publicado pelo GitHub Pages; `docs/index.html` redireciona para ele). Ver "Publicar" abaixo.

## Resultado atual

| Item | Situação |
|---|---|
| Modelo escolhido pela validação (2024) | Regressão linear |
| Teste (2025): MAE do modelo | ver `relatorios/avaliacao_teste.json` |
| Supera a linha de base de persistência | sim |
| Supera a linha de base da média do treino | sim |
| Veredito oficial | **APROVADO**: erro abaixo das duas linhas de base e dentro do limite de MAE |

Limite de MAE: o erro do teste não pode passar do erro da persistência na validação (2024). A diferença para a persistência no teste não é estatisticamente significativa (ver `relatorios/incerteza.json`).

## Estrutura

```
.
├── dados/
│   ├── bruto/        entradas originais, nunca alteradas (MANIFEST.json com SHA-256)
│   ├── tratado/      gerado: base limpa e integrada
│   ├── features/     gerado: atributos
│   └── split/        gerado: partições temporais
├── src/              pipeline, uma etapa por script
│   ├── config.py                 parâmetros do experimento
│   ├── 01_ingestao.py            confere a base bruta (CSV × XLSX, hash)
│   ├── 02_limpeza.py             recorte 2022–2025, tipos e controles de qualidade
│   ├── 03_integracao.py          integra o IPCA pela chave 'ano' e confere a correção
│   ├── 04_atributos.py           atributos defasados, teste de vazamento e ficha
│   ├── 05_split.py               separação temporal e hash do teste
│   ├── 06_modelagem.py           linhas de base, seleção na validação, avaliação no teste
│   ├── 07_exportar_site.py       gera docs/dados.js para o site
│   ├── 00_coleta.py              opcional: coleta SICONFI/IBGE 2000–2026 (não alimenta o modelo)
│   └── run_pipeline.py           executa 01–07 em ordem
├── tests/            testes de integridade (vazamento, partições, controles, site)
├── .github/workflows/ integração contínua: roda o pipeline e os testes a cada envio
├── modelos/          gerado: modelo treinado (joblib)
├── relatorios/       métricas, controles, split e previsões do teste
├── docs/             site (dashboard.html, index.html, dados.js) e fichas dos atributos
├── MELHORIAS.md      sugestões priorizadas para as próximas iterações
└── notebooks/        exploração e coleta original; não fazem parte do pipeline
```

## Como rodar

Requer Python 3.10 ou superior.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/run_pipeline.py         # do dado bruto ao site, em ~10 s
pytest -q tests                    # testes de integridade
```

Para abrir o site localmente, abra `docs/dashboard.html` no navegador. O Chart.js está em `docs/vendor/`, então funciona sem internet.

A avaliação de teste é executada uma única vez. Na primeira execução ela é registrada em `relatorios/avaliacao_teste.json`. Execuções seguintes reaproveitam esse registro. Refazê-la exige `python src/06_modelagem.py --forcar`, e isso deve ser justificado no relatório técnico.

## Metodologia (resumo)

- **Alvo:** receita tributária própria do município no exercício *t*, em reais de 2025.
- **Pergunta:** dado o histórico até *t−1*, qual é a receita de *t*?
- **Atributos:** receita real de *t−1*, receita per capita de *t−1* e população de *t−1*. Nenhum atributo usa informação do próprio exercício.
- **Partições:** treino 2023 · validação 2024 (escolha do modelo) · refit em 2023–2024 · teste 2025.
- **Linhas de base:** média do treino e persistência (repete *t−1*), calculadas antes dos modelos.
- **Ausências:** seis registros sem arrecadação informada ficam nulos. Não são zerados nem imputados.
- **Estimativa para 2026:** usa os atributos de 2025. O horizonte ainda depende de decisão da equipe.

## Coleta (opcional)

`src/00_coleta.py` consulta as APIs do SICONFI e do IBGE para o período 2000–2026 e grava em `dados/coleta/`. Ele não é executado pelo `run_pipeline.py` e não alimenta o modelo, que usa a base já fechada em `dados/bruto/`. Use-o para inspecionar a disponibilidade dos anos antes de ampliar a janela do modelo. Ele depende de rede e ainda não foi validado contra as APIs em todos os anos.

## Decisões pendentes da equipe

- [ ] Unidade monetária da previsão (o pipeline usa reais de 2025).
- [ ] Exercício futuro a estimar (o site mostra 2026, marcado como experimental).

## Limitações

- A série tem apenas quatro exercícios (2022 a 2025), e o treino usa só 2023 e 2024.
- A população de 2023 é a do Censo 2022 repetida, não uma estimativa independente.
- Os resultados dependem da classificação contábil do SICONFI e da consistência das declarações municipais.
- Um bom resultado agregado pode esconder erros grandes em municípios específicos. Os maiores erros estão nas capitais e cidades de maior porte, e o site mostra o erro por faixa populacional.
- As previsões são estimativas estatísticas, não valores oficiais.

## Publicar no GitHub Pages

1. Envie o repositório ao GitHub.
2. Em **Settings → Pages**, escolha **Deploy from a branch**, branch `main` e pasta `/docs`. O GitHub Pages gratuito exige repositório público.
3. O site ficará em `https://<usuario>.github.io/<repositorio>/` e abrirá o dashboard.

## Dados e fontes

- SICONFI / Tesouro Nacional: DCA Anexo I-C, receita tributária realizada (conta `RO1.1.0.0.00.0.0`).
- IBGE SIDRA: população (tabelas 6579 e 4709) e IPCA (tabela 1737, variável 2266).

Os dados são públicos e não contêm informações pessoais.

## Uso de IA generativa

- Tivemos ajuda do claudecode para correções em códigos para linguagens da qual não temos conhecimentos prático bastante, além de nos ajudar em pesquisas e ideias para melhorias do nosso projeto.

## Equipe

Chrystian, Bruno e Fábio.
