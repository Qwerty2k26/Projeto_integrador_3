# Sugestões de melhoria

Lista priorizada, da mais importante para a banca à mais acessória. Os itens marcados como **feito** já estão nesta versão.

## 1. Rigor estatístico

- **Feito:** o crescimento de 2022 a 2025 usa só os municípios com dado nos dois anos (painel balanceado, n = 218). Antes misturava totais de conjuntos diferentes.
- **Feito:** a receita per capita usa a população só dos municípios com receita informada.
- **Feito:** o rótulo "ganho modesto/relevante" foi substituído pelo valor numérico da redução do erro, porque o limiar de 15% não tinha justificativa.
- **Feito:** a linha "Baseline: média do treino" saiu do gráfico de validação, pois a escala dela escondia os modelos.
- **Pendente:** intervalo de confiança do MAE por bootstrap e teste de comparação de erros (Diebold-Mariano) entre o modelo e a persistência. Sem isso, a diferença de 19,6% pode ser ruído de 218 observações.
- **Pendente:** avaliar com mais de dois anos de treino. Hoje o treino tem só 2023, o que limita qualquer conclusão. Isso exige um protocolo novo, com nova avaliação de teste, e a equipe deve decidir antes se vale a pena.
- **Pendente:** modelo em logaritmo ou em receita per capita, com comparação na validação. Receitas de cidades grandes dominam o erro absoluto.

## 2. Decisões da equipe

- Definir e justificar `LIMITE_MAE` em `src/config.py`. Sem isso, o veredito fica pendente.
- Confirmar a unidade monetária (reais de 2025) e o horizonte da estimativa de 2026.
- Escolher a licença do repositório e registrar as condições de uso dos dados do SICONFI e do IBGE.
- Preencher a seção "Uso de IA generativa" do README, como exige a disciplina.

## 3. Requisito da disciplina: segunda fonte

As aulas pedem uma segunda fonte integrada. Hoje o projeto usa SICONFI com IBGE, e ambos entram pré-integrados na coleta. Uma fonte nova (por exemplo, a do Projeto II) deve ser integrada na etapa `03_integracao.py`, com as mesmas conferências de chave e de contagem.

## 4. Aplicação web

- **Feito:** seletor com os 223 municípios, dashboard em abas, comparação de até três municípios e download da tabela em CSV.
- **Pendente:** exibir intervalo de previsão por município, e não só o ponto estimado.
- **Pendente:** deixar explícito, na tabela de histórico, quais anos são reais e quais são estimados.
- **Pendente:** gráfico com o erro por município (já há o top 10), para mostrar a dispersão completa.
- **Pendente:** versão de impressão, útil para a apresentação.

## 5. Engenharia e reprodutibilidade

- **Feito:** testes de integridade (vazamento, partições, controles, site) rodam a cada envio no GitHub Actions (`.github/workflows/testes.yml`).
- **Feito:** a coleta 2000–2026 está em `src/00_coleta.py`, fora do pipeline principal, com checkpoint.
- **Pendente:** validar a coleta contra as APIs. Ela não foi executada de ponta a ponta, porque o acesso à rede estava bloqueado no ambiente de desenvolvimento.
- **Pendente:** fixar a versão exata das bibliotecas (`requirements.txt` usa limites mínimos). Pequenas diferenças de ponto flutuante já apareceram entre execuções.
- **Pendente:** dependência do Chart.js do CDN. Uma cópia local evita que o gráfico falhe offline.

## 6. Ordem sugerida antes da entrega

1. Definir `LIMITE_MAE` e fechar as decisões da seção 2.
2. Preencher a seção de IA generativa.
3. Publicar no GitHub Pages e conferir o gráfico no navegador.
4. Se houver tempo, fazer o intervalo bootstrap (item 1).
