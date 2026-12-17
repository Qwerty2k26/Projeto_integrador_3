"""Configuração central do pipeline. Todos os parâmetros do experimento ficam aqui."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

BRUTO = RAIZ / "dados" / "bruto"
TRATADO = RAIZ / "dados" / "tratado"
FEATURES_DIR = RAIZ / "dados" / "features"
SPLIT_DIR = RAIZ / "dados" / "split"
MODELOS_DIR = RAIZ / "modelos"
RELATORIOS_DIR = RAIZ / "relatorios"
DOCS_DIR = RAIZ / "docs"

# Entradas brutas (nunca alteradas pelo pipeline)
# Base nova (v3): 223 municípios × 2000–2025. Receita nominal de 2018 a 2025; população e IPCA só de 2022.
ARQ_CSV = BRUTO / "base_integrada_PI3Atualizada_2000_2025.csv"
# Base anterior (v2): 2020–2025, usada só para conferir que a base nova preserva os valores já validados.
ARQ_CSV_ANTERIOR = BRUTO / "base_integrada_PI3Atualizada.csv"
ARQ_XLSX = BRUTO / "base_integrada_PI3ATualizada.xlsx"

# Janela do modelo: 2022 serve de fonte de atributos; o treino começa em 2023.
# Antes de 2022 não há IPCA nem população na base, então não há receita real.
ANOS_MODELO = [2022, 2023, 2024, 2025]
ANOS_SOMENTE_NOMINAIS = [2018, 2019, 2020, 2021]
N_MUNICIPIOS = 223
N_LINHAS_ESPERADAS = 892  # 223 municípios × 4 exercícios

# Seis ausências de arrecadação reportadas (nulas, nunca zeros)
AUSENTES_ESPERADOS = {
    ("Arara", 2025), ("Damião", 2022), ("Marcação", 2025),
    ("Paulista", 2024), ("Pilar", 2025), ("Riachão", 2025),
}

# Experimento
SEMENTE = 42
ALVO = "receita_tributaria_real_2025"  # receita de cada exercício em preços de 2025
FEATURES = [
    "receita_real_lag1",
    "receita_real_per_capita_lag1",
    "populacao_lag1",
]
# variacao_receita_lag1 é calculada para documentação, mas não entra no modelo:
# exige t−2 e removeria todo o treino de 2023.

# Partições temporais
ANOS_TREINO_DESENV = [2023]
ANO_VALIDACAO = 2024
ANOS_TREINO_FINAL = [2023, 2024]
ANO_TESTE = 2025

# ---------------------------------------------------------------------------
# Métrica e critério de sucesso
#
# MAE (erro absoluto médio) = média de |receita real de t − previsão| em reais de 2025,
# calculada sobre os municípios com dado no conjunto avaliado.
#
# Limite de MAE (definido pela equipe):
#   "persistencia_validacao": o MAE do teste precisa ser no máximo o MAE que a
#   persistência (repetir o ano anterior) teve na VALIDAÇÃO de 2024. A regra usa só a
#   validação, então o teste não é consultado para definir o limite.
#   Para trocar por um número fixo em reais, escreva o valor (ex.: 1_500_000).
#   Use None para não emitir veredito.
# ---------------------------------------------------------------------------
LIMITE_MAE = "persistencia_validacao"
REGRA_LIMITE_MAE = "persistencia_validacao"  # rótulo registrado no relatório

# Faixas populacionais para análise de erro
FAIXAS_POP = [0, 10_000, 20_000, 50_000, 100_000, float("inf")]
ROTULOS_FAIXAS = ["até 10 mil", "10 a 20 mil", "20 a 50 mil", "50 a 100 mil", "acima de 100 mil"]

# Incerteza (bootstrap) e semente própria
N_BOOTSTRAP = 5000


def garantir_pastas():
    for pasta in [TRATADO, FEATURES_DIR, SPLIT_DIR, MODELOS_DIR, RELATORIOS_DIR, DOCS_DIR / "fichas"]:
        pasta.mkdir(parents=True, exist_ok=True)
