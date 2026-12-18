# Status das melhorias

Lista atualizada em 17/12/2026. Itens **feito** já estão nesta versão.

## 1. Rigor estatístico

- **Feito:** crescimento de 2022 a 2025 com painel balanceado (n = 218).
- **Feito:** receita per capita usa a população só dos municípios com receita informada.
- **Feito:** intervalo de confiança do MAE por bootstrap (5.000 reamostras de municípios).
- **Feito:** teste Diebold-Mariano do modelo contra a persistência. Resultado: p = 0,157, sem significância a 5%.
- **Feito:** variantes em logaritmo e per capita testadas só na validação. A per capita teve MAE 25% menor na validação, mas não substituiu o modelo oficial, porque o teste de 2025 já foi usado.
- **Pendente:** confirmar se a vantagem da per capita se mantém na validação (bootstrap sobre os municípios de 2024).
- **Pendente:** avaliar com mais de dois anos de treino. Exige nova base (IPCA e população de 2018 a 2021) e um protocolo novo de avaliação.

## 2. Decisões da equipe

- **Feito:** limite de MAE definido (MAE do teste ≤ MAE da persistência na validação) e aprovado pela equipe.
- **Pendente:** decidir se o modelo oficial muda para a per capita. Trocar exige reavaliar o teste com justificativa, ou usar 2026 como novo teste.
- **Pendente:** confirmar a unidade monetária (reais de 2025) e o horizonte da estimativa de 2026.
- **Pendente:** escolher a licença do repositório e registrar as condições de uso dos dados do SICONFI e do IBGE.

## 3. Requisito da disciplina: segunda fonte

- **Pendente:** integrar uma segunda fonte em `src/03_integracao.py`, com as mesmas conferências de chave e de contagem. Hoje o projeto usa SICONFI com IBGE.

## 4. Aplicação web

- **Feito:** seletor de municípios em lista, com busca e até 5 escolhidos. Gráfico com série real (2022–2025) ou nominal (2018–2025).
- **Feito:** Chart.js local, funciona sem internet.
- **Feito:** erro por faixa populacional, com MAE e mediana do erro percentual.
- **Pendente:** intervalo de previsão por município, e não só o ponto estimado.
- **Pendente:** marcar na tabela de histórico quais anos são reais e quais são nominais.
- **Pendente:** versão de impressão, útil para a apresentação.

## 5. Engenharia e reprodutibilidade

- **Feito:** testes de integridade rodam a cada envio (`.github/workflows/testes.yml`).
- **Feito:** versões das bibliotecas fixadas em `requirements.txt`.
- **Feito:** notebook de modelagem roda do zero, com kernel reiniciado.
- **Feito:** modelo treinado versionado em `modelos/`.
- **Pendente:** validar a coleta `00_coleta.py` contra as APIs, ainda não executada de ponta a ponta.

## 6. Antes da Entrega 2 (domingo, 20/12, 23h59, no SUAP)

1. Subir o repositório atualizado no GitHub (ver o passo a passo entregue junto com este arquivo).
2. Publicar o site em Settings → Pages e confirmar que o painel abre.
3. Preencher o plano do recesso com a equipe inteira.
