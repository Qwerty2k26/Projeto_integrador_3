"""Etapa 7 · Exportação para o site.

Gera docs/dados.js (usado pelo site, funciona abrindo o arquivo direto no navegador)
e docs/dados.json (o mesmo conteúdo, para inspeção). Inclui:
- histórico real 2022–2025 por município (preços de 2025);
- receita nominal de 2018 a 2021, sem deflator (a base não traz IPCA desses anos);
- previsão de 2025 (teste, do modelo) e estimativa de 2026 (horizonte pendente);
- incerteza: IC bootstrap do MAE e teste Diebold-Mariano.
"""
import json
from datetime import datetime

import joblib
import numpy as np
import pandas as pd

from config import (ALVO, ANOS_SOMENTE_NOMINAIS, ARQ_CSV, DOCS_DIR, FEATURES, FEATURES_DIR,
                    MODELOS_DIR, RELATORIOS_DIR, TRATADO, garantir_pastas)


def num(x):
    return None if pd.isna(x) else round(float(x), 2)


def main():
    garantir_pastas()
    base = pd.read_csv(TRATADO / "base_integrada.csv", dtype={"cod_ibge": str})
    nova = pd.read_csv(ARQ_CSV, dtype={"cod_ibge": str}, encoding="utf-8-sig")
    modelo = joblib.load(MODELOS_DIR / "modelo_final.joblib")
    teste = pd.read_csv(RELATORIOS_DIR / "previsoes_teste.csv", dtype={"cod_ibge": str})
    metricas = json.loads((RELATORIOS_DIR / "metricas.json").read_text(encoding="utf-8"))
    controles = json.loads((RELATORIOS_DIR / "controles_qualidade.json").read_text(encoding="utf-8"))
    incerteza = json.loads((RELATORIOS_DIR / "incerteza.json").read_text(encoding="utf-8"))
    exploratorio = pd.read_csv(RELATORIOS_DIR / "exploratorio_validacao.csv")

    # Estimativa 2026: atributos construídos a partir de 2025
    b25 = base[base["ano"] == 2025].set_index("cod_ibge")
    f26 = pd.DataFrame(index=b25.index)
    f26["receita_real_lag1"] = b25[ALVO]
    f26["populacao_lag1"] = b25["populacao"]
    f26["receita_real_per_capita_lag1"] = f26["receita_real_lag1"] / f26["populacao_lag1"]
    ok = f26[FEATURES].notna().all(axis=1)
    prev26 = pd.Series(np.nan, index=f26.index)
    if ok.any():
        prev26.loc[ok] = modelo.predict(f26.loc[ok, FEATURES])

    prev25 = teste.set_index("cod_ibge")["previsao"]
    nominal_antigo = nova[nova["ano"].isin(ANOS_SOMENTE_NOMINAIS)]

    municipios = []
    for cod, grupo in base.sort_values("ano").groupby("cod_ibge"):
        nome = grupo["municipio"].iloc[0]
        historico = [{"ano": int(r["ano"]), "receita_real": num(r[ALVO]),
                      "receita_nominal": num(r["receita_tributaria"]), "populacao": num(r["populacao"])}
                     for _, r in grupo.iterrows()]
        antigos = nominal_antigo[nominal_antigo["cod_ibge"] == cod].sort_values("ano")
        nominais_antigos = [{"ano": int(r["ano"]), "receita_nominal": num(r["receita_tributaria"])}
                            for _, r in antigos.iterrows()]
        real25 = grupo.loc[grupo["ano"] == 2025, ALVO]
        p25 = prev25.get(cod, np.nan)
        municipios.append({
            "cod": cod,
            "nome": nome,
            "historico": historico,
            "historico_nominal_anterior": nominais_antigos,
            "previsao_2025": num(p25),
            "previsao_2026": num(prev26.get(cod, np.nan)),
            "erro_2025": num(real25.iloc[0] - p25) if len(real25) and not pd.isna(p25) and not pd.isna(real25.iloc[0]) else None,
        })

    teste["faixa_populacional"] = teste["faixa_populacional"].astype(str)
    faixas = []
    for faixa, g in teste.groupby("faixa_populacional", observed=True):
        faixas.append({"faixa": faixa, "municipios": int(len(g)), "MAE": num(g["erro_abs"].mean()),
                       "mediana_erro_percentual": num(g["erro_abs_pct"].median() * 100)})
    ordem = {r: i for i, r in enumerate(["até 10 mil", "10 a 20 mil", "20 a 50 mil", "50 a 100 mil", "acima de 100 mil"])}
    faixas.sort(key=lambda d: ordem.get(d["faixa"], 99))

    t = metricas["teste"]
    dados = {
        "gerado_em": datetime.now().isoformat(timespec="minutes"),
        "projeto": "Previsão da arrecadação tributária municipal (PB) · Projeto Integrador III · UEPB · Equipe 3",
        "alvo": "Receita tributária própria, em reais de 2025",
        "metrica": "MAE = média do erro absoluto, em reais de 2025, no teste de 2025 (218 municípios)",
        "modelo": metricas["modelo_escolhido"],
        "atributos": FEATURES,
        "avaliacao_teste": {
            "ano": 2025,
            "modelo": t["modelo"],
            "baseline_media": t["baseline_media"],
            "baseline_persistencia": t["baseline_persistencia"],
            "veredito": t["veredito"],
            "limite_mae": t["limite_mae"],
            "limite_mae_regra": t.get("limite_mae_regra"),
            "supera_persistencia": t["supera_persistencia"],
            "supera_media": t["supera_media"],
        },
        "incerteza": incerteza,
        "exploratorio": exploratorio.to_dict(orient="records"),
        "validacao": metricas["validacao"],
        "faixas_populacionais": faixas,
        "controles": controles,
        "municipios": municipios,
        "limitacoes": [
            "A janela de modelagem tem 2022 a 2025 em reais. A base nova traz receita nominal de 2018 a 2021, mas sem IPCA nem população desses anos, então esses valores não são deflacionados.",
            "O treino usa só 2023 e 2024. Com tão poucos anos, a comparação com a persistência não é estatisticamente conclusiva (ver teste Diebold-Mariano).",
            "Seis registros sem arrecadação informada são mantidos como ausentes, nunca como zero.",
            "A população de 2023 é a do Censo 2022 repetida, não uma estimativa independente.",
            "Os resultados dependem da classificação contábil do SICONFI e da consistência das declarações municipais.",
            "A previsão para 2026 é uma estimativa estatística experimental, não um valor oficial.",
            "O MAE agregado é puxado pelas cidades grandes (a maior receita é de R$ 1,3 bi; a mediana é de R$ 2,2 mi).",
        ],
    }

    (DOCS_DIR / "dados.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    (DOCS_DIR / "dados.js").write_text("window.DADOS = " + json.dumps(dados, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"Site atualizado: {len(municipios)} municípios em docs/dados.js")


if __name__ == "__main__":
    main()
