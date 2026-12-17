"""Testes das regras de integridade do projeto.

Rodar depois do pipeline:
    python src/run_pipeline.py
    pytest -q tests
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
TRATADO = RAIZ / "dados" / "tratado"
BRUTO = RAIZ / "dados" / "bruto"
FEATURES_DIR = RAIZ / "dados" / "features"
SPLIT_DIR = RAIZ / "dados" / "split"
RELATORIOS = RAIZ / "relatorios"
DOCS = RAIZ / "docs"

ALVO = "receita_tributaria_real_2025"
FEATURES = ["receita_real_lag1", "receita_real_per_capita_lag1", "populacao_lag1"]


def test_base_tem_892_linhas_sem_duplicatas():
    base = pd.read_csv(TRATADO / "base_integrada.csv", dtype={"cod_ibge": str})
    assert len(base) == 892
    assert not base.duplicated(["cod_ibge", "ano"]).any()
    assert base["cod_ibge"].nunique() == 223


def test_ausencias_sao_nulas_e_nao_zero():
    base = pd.read_csv(TRATADO / "base_integrada.csv", dtype={"cod_ibge": str})
    nulos = base[base["receita_tributaria"].isna()]
    assert len(nulos) == 6
    assert set(zip(nulos["municipio"], nulos["ano"])) == {
        ("Arara", 2025), ("Damião", 2022), ("Marcação", 2025),
        ("Paulista", 2024), ("Pilar", 2025), ("Riachão", 2025),
    }


def test_base_nova_preserva_registros_anteriores():
    """A base nova (2000–2025) não pode alterar os valores já validados (2020–2025)."""
    manifesto = json.loads((BRUTO / "MANIFEST.json").read_text(encoding="utf-8"))
    assert manifesto["base_anterior"]["divergencias_csv_x_xlsx"] == 0
    assert manifesto["registros_anteriores_preservados_na_base_nova"] == 1338
    nova = pd.read_csv(BRUTO / "base_integrada_PI3Atualizada_2000_2025.csv", dtype={"cod_ibge": str}, encoding="utf-8-sig")
    anterior = pd.read_csv(BRUTO / "base_integrada_PI3Atualizada.csv", dtype={"cod_ibge": str}, encoding="utf-8-sig")
    m = anterior.merge(nova, on=["cod_ibge", "ano"], suffixes=("_a", "_n"), how="left", indicator=True)
    assert (m["_merge"] == "both").all()
    for c in ["receita_tributaria", "populacao", "receita_tributaria_real_2025"]:
        assert np.allclose(m[f"{c}_a"], m[f"{c}_n"], equal_nan=True)


def test_sem_vazamento_no_lag():
    """O atributo receita_real_lag1 de t tem que ser exatamente o alvo de t−1."""
    df = pd.read_csv(FEATURES_DIR / "base_features.csv", dtype={"cod_ibge": str})
    ref = df[["cod_ibge", "ano", ALVO]].copy()
    ref["ano"] = ref["ano"] + 1
    m = df[["cod_ibge", "ano", "receita_real_lag1"]].merge(
        ref.rename(columns={ALVO: "alvo_anterior"}), on=["cod_ibge", "ano"], how="left")
    assert np.allclose(m["receita_real_lag1"], m["alvo_anterior"], equal_nan=True)


def test_atributos_sao_todos_defasados_em_um_ano():
    """Nenhum atributo pode usar informação do próprio exercício t."""
    assert ALVO not in FEATURES
    assert all("lag1" in f for f in FEATURES)


def test_particoes_temporais_sao_disjuntas():
    treino = pd.read_csv(SPLIT_DIR / "final_treino.csv", dtype={"cod_ibge": str})
    teste = pd.read_csv(SPLIT_DIR / "teste_final.csv", dtype={"cod_ibge": str})
    assert set(treino["ano"]) == {2023, 2024}
    assert set(teste["ano"]) == {2025}
    assert not set(zip(treino["cod_ibge"], treino["ano"])) & set(zip(teste["cod_ibge"], teste["ano"]))


def test_modelo_escolhido_e_o_de_menor_mae_na_validacao():
    metricas = json.loads((RELATORIOS / "metricas.json").read_text(encoding="utf-8"))
    candidatos = [r for r in metricas["validacao"] if not r["modelo"].startswith("Baseline")]
    melhor = min(candidatos, key=lambda r: r["MAE"])["modelo"]
    assert metricas["modelo_escolhido"] == melhor


def test_limite_de_mae_vem_so_da_validacao():
    """O limite é o MAE da persistência na validação, sem consultar o teste."""
    metricas = json.loads((RELATORIOS / "metricas.json").read_text(encoding="utf-8"))
    pers_val = next(r for r in metricas["validacao"] if r["modelo"] == "Baseline: persistência")["MAE"]
    registro = json.loads((RELATORIOS / "avaliacao_teste.json").read_text(encoding="utf-8"))
    assert registro["limite_mae_regra"] == "persistencia_validacao"
    assert abs(registro["limite_mae"] - pers_val) < 1e-6


def test_avaliacao_de_teste_registrada_uma_vez_e_com_veredito_coerente():
    registro = json.loads((RELATORIOS / "avaliacao_teste.json").read_text(encoding="utf-8"))
    # Data da primeira e única avaliação do teste (10/12/2026)
    assert registro["avaliado_em"].startswith("2026-12-10")
    assert registro["modelo_escolhido"]
    esperado = registro["limite_mae"] is not None
    assert (registro["criterio_limite"] is not None) == esperado
    if registro["criterio_limite"] is not None:
        aprovado = registro["supera_media"] and registro["supera_persistencia"] and registro["criterio_limite"]
        assert registro["veredito"].startswith("APROVADO") == bool(aprovado)


def test_controles_de_qualidade_criticos_passaram():
    controles = json.loads((RELATORIOS / "controles_qualidade.json").read_text(encoding="utf-8"))
    assert all(c["ok"] for c in controles if c["critico"])


def test_incerteza_e_coerente():
    inc = json.loads((RELATORIOS / "incerteza.json").read_text(encoding="utf-8"))["teste_2025"]
    lo, hi = inc["MAE_modelo"]["IC95_bootstrap"]
    assert lo <= inc["MAE_modelo"]["valor"] <= hi
    assert 0 <= inc["diebold_mariano_perda_absoluta"]["p_valor_bicaudal"] <= 1


def test_site_tem_todos_os_municipios_e_incerteza():
    texto = (DOCS / "dados.js").read_text(encoding="utf-8")
    dados = json.loads(texto[len("window.DADOS = "):].rstrip().rstrip(";"))
    assert len(dados["municipios"]) == 223
    assert dados["avaliacao_teste"]["veredito"]
    assert "incerteza" in dados and "exploratorio" in dados
    assert all("historico_nominal_anterior" in m for m in dados["municipios"])


def test_chart_js_e_local():
    """O gráfico precisa funcionar sem internet: a biblioteca vem da pasta docs/vendor."""
    html = (DOCS / "dashboard.html").read_text(encoding="utf-8")
    assert 'src="vendor/chart.umd.js"' in html
    assert (DOCS / "vendor" / "chart.umd.js").exists()
