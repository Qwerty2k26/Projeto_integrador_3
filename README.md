# Arrecadação tributária municipal da Paraíba: modelo, pipeline e site

Projeto Integrador III · Tecnologia em Ciência de Dados · UEPB · Equipe 3 (Chrystian, Bruno e Fábio)

Previsão da receita tributária própria dos 223 municípios paraibanos, em reais de 2025, com um site público para consulta por município.

**Site:** `docs/dashboard.html` (publicado pelo GitHub Pages; `docs/index.html` redireciona para ele). Veja "Publicar no GitHub Pages" no fim deste arquivo.

## Resultado atual

| Item | Situação |
|---|---|
| Modelo escolhido pela validação (2024) | Regressão linear |
| MAE do modelo no teste (2025) | R$ 1,02 mi (IC 95%: R$ 623 mil a R$ 1,60 mi) |
| MAE da persistência no teste | R$ 1,27 mi |
| MAE da média do treino no teste | R$ 17,0 mi |
| Veredito (limite de MAE, aprovado pela equipe) | **APROVADO** |
| Diferença para a persistência | **Não é estatisticamente significativa** (p = 0,157; IC 95% cruza zero) |

O modelo tem erro menor que as duas linhas de base, mas a evidência estatística dessa melhora é fraca. Com dois anos de treino, essa é a principal limitação do estudo. Detalhes em `relatorios/incerteza.json`.

## Métrica e critério de sucesso

- **MAE (erro absoluto médio):** média de |receita real − previsão|, em reais de 2025, sobre os municípios avaliados.
- **Limite de MAE:** o MAE do teste não pode passar do MAE da persistência na **validação** (2024), que é R$ 1,73 mi. A regra usa só a validação, então o teste não é consultado para definir o limite. O valor e a regra ficam em `src/config.py`.

## Estrutura

```
.
├── dados/
│   ├── bruto/        entradas originais, nunca alteradas (MANIFEST.json com SHA-256)
│   ├── tratado/      gerado: base limpa e integrada
│   ├── features/     gerado: atributos
│   └── split/        gerado: partições temporais
├── src/              pipeline, uma etapa por script
│   ├── config.py                 parâmetros do experimento e regra do limite de MAE
│   ├── 01_ingestao.py            confere a base nova e a anterior (CSV × XLSX, hash)
│   ├── 02_limpeza.py             recorte 2022–2025, tipos e controles de qualidade
│   ├── 03_integracao.py          integra o IPCA pela chave 'ano' e confere a correção
│   ├── 04_atributos.py           atributos defasados, teste de vazamento e ficha
│   ├── 05_split.py               separação temporal e hash do teste
│   ├── 06_modelagem.py           linhas de base, seleção na validação, avaliação no teste
│   ├── 08_incerteza.py           IC bootstrap, Diebold-Mariano e variantes na validação
│   ├── 07_exportar_site.py       gera docs/dados.js para o site
│   ├── 00_coleta.py              opcional: coleta SICONFI/IBGE 2000–2026 (não alimenta o modelo)
│   └── run_pipeline.py           executa 01–08 em ordem
├── test/             testes de integridade (vazamento, partições, controles, site)
├── .github/workflows/ integração contínua: roda o pipeline e os testes a cada envio
├── modelos/          modelo treinado, versionado (modelo_final.joblib); o painel não depende dele
├── relatorios/       métricas, controles, split, incerteza e previsões do teste
├── docs/             site (dashboard.html, index.html, dados.js, vendor/) e fichas dos atributos
├── MELHORIAS.md      status das sugestões e pendências
└── notebooks/
    ├── PI3_pipeline_modelagem.ipynb   roda o pipeline do zero e mostra os resultados
    ├── coleta/                        coleta original (não faz parte do pipeline)
    └── arquivo/                       versão anterior do notebook, só como histórico
```

## Como rodar

Requer Python 3.13 (versão usada nos resultados). As versões exatas das bibliotecas estão em `requirements.txt`.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/run_pipeline.py         # do dado bruto ao site, em poucos segundos
pytest -q test                     # testes de integridade
```

Para ver a análise completa, abra `notebooks/PI3_pipeline_modelagem.ipynb` e escolha **Kernel → Restart & Run All**. O notebook roda o pipeline do zero e não reavalia o teste.

Para abrir o site localmente, abra `docs/dashboard.html` no navegador. O Chart.js está em `docs/vendor/`, então funciona sem internet.

**Avaliação de teste:** é executada uma única vez, em 10/12/2026, e registrada em `relatorios/avaliacao_teste.json`. Execuções seguintes reaproveitam esse registro. Refazê-la exige `python src/06_modelagem.py --forcar`, com justificativa documentada no relatório técnico.

## Metodologia (resumo)

- **Alvo:** receita tributária própria do município no exercício *t*, em reais de 2025.
- **Pergunta:** dado o histórico até *t−1*, qual é a receita de *t*?
- **Atributos:** receita real de *t−1*, receita per capita de *t−1* e população de *t−1*. Nenhum atributo usa informação do próprio exercício.
- **Partições:** treino 2023 · validação 2024 (escolha do modelo) · refit em 2023–2024 · teste 2025.
- **Linhas de base:** média do treino e persistência (repete *t−1*), calculadas antes dos modelos.
- **Ausências:** seis registros sem arrecadação informada ficam nulos. Não são zerados nem imputados.
- **Estimativa para 2026:** usa os atributos de 2025. O horizonte ainda depende de decisão da equipe.

## Coleta (opcional)

`src/00_coleta.py` consulta as APIs do SICONFI e do IBGE para o período 2000–2026 e grava em `dados/coleta/`. Ele não é executado pelo `run_pipeline.py` e não alimenta o modelo. Ele depende de rede e ainda não foi validado contra as APIs em todos os anos.

## Limitações

- A janela do modelo tem apenas quatro exercícios (2022 a 2025). O treino usa só 2023 e 2024.
- A base nova traz receita nominal de 2018 a 2021, mas sem IPCA nem população desses anos. Esses valores não são deflacionados e não entram no modelo.
- A diferença entre o modelo e a persistência no teste não é estatisticamente significativa (ver acima).
- A população de 2023 é a do Censo 2022 repetida, não uma estimativa independente.
- Os resultados dependem da classificação contábil do SICONFI e da consistência das declarações municipais.
- O MAE agregado é puxado pelas cidades grandes: os 5 maiores erros somam cerca de 45% do erro total. O site mostra o erro por faixa populacional.
- As previsões são estimativas estatísticas, não valores oficiais.

## Dados e fontes

- **Base:** `dados/bruto/base_integrada_PI3Atualizada_2000_2025.csv` (223 municípios, 2000 a 2025). Os registros de 2020 a 2025 são idênticos aos da base anterior, validada contra o XLSX.
- SICONFI / Tesouro Nacional: DCA Anexo I-C, receita tributária realizada (conta `RO1.1.0.0.00.0.0`).
- IBGE SIDRA: população (tabelas 6579 e 4709) e IPCA (tabela 1737, variável 2266).

Os dados são públicos e não contêm informações pessoais.

## Uso de IA generativa

- Tivemos ajuda do claudecode para correções em códigos para linguagens da qual não temos conhecimentos prático bastante, além de nos ajudar em pesquisas e ideias para melhorias do nosso projeto.

## Equipe

Chrystian Sousa Claudino, Bruno Ribeiro e Fábio Daniel.

## Publicar no GitHub Pages

1. No repositório, vá em **Settings → Pages**.
2. Em **Source**, escolha **Deploy from a branch**.
3. Em **Branch**, escolha `main` e a pasta `/docs`. Clique em **Save**.
4. Espere 1 a 2 minutos. O endereço aparece no topo da página, no formato `https://<usuario>.github.io/<repositorio>/`.
5. Abra o endereço numa aba anônima para confirmar que o painel carrega.

O repositório precisa ser público para o Pages gratuito funcionar.
