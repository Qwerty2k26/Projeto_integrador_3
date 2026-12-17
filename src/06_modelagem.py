"""Etapa 6 · Modelagem.

1. Calcula as linhas de base usando somente o treino.
2. Treina os candidatos em 2023 e escolhe pelo menor MAE na validação (2024).
3. Define o limite de MAE (LIMITE_MAE, em config.py) usando só a validação.
4. Refita o escolhido em 2023–2024 e avalia no teste (2025), uma única vez.
5. Emite o veredito com base nos números registrados do teste.

A avaliação de teste é registrada na primeira execução e reaproveitada depois.
Para refazê-la é preciso --forcar, com justificativa documentada. O veredito é
recalculado a partir do registro, então mudar o limite não exige reavaliar o teste.
"""
import json
import sys
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

from config import (ALVO, FAIXAS_POP, FEATURES, LIMITE_MAE, MODELOS_DIR, RELATORIOS_DIR,
                    REGRA_LIMITE_MAE, ROTULOS_FAIXAS, SEMENTE, SPLIT_DIR, garantir_pastas)


def metricas(y_real, y_previsto):
    y_real = np.asarray(y_real, dtype=float)
    y_previsto = np.asarray(y_previsto, dtype=float)
    erro = y_real - y_previsto
    return {"MAE": float(np.mean(np.abs(erro))),
            "RMSE": float(np.sqrt(np.mean(erro ** 2))),
            "n": int(len(y_real))}


def candidatos():
    return {
        "Regressão linear": make_pipeline(StandardScaler(), LinearRegression()),
        "Árvore (profundidade 2)": DecisionTreeRegressor(max_depth=2, random_state=SEMENTE),
        "Árvore (profundidade 3)": DecisionTreeRegressor(max_depth=3, random_state=SEMENTE),
        "Árvore (profundidade 4)": DecisionTreeRegressor(max_depth=4, random_state=SEMENTE),
        "Random Forest": RandomForestRegressor(n_estimators=300, max_depth=4, min_samples_leaf=5,
                                               random_state=SEMENTE, n_jobs=-1),
    }


def limite_mae_resolvido(mae_persistencia_validacao):
    """Converte LIMITE_MAE (regra ou número fixo) em um valor em reais. None = sem veredito."""
    if LIMITE_MAE is None:
        return None, "sem limite definido"
    if LIMITE_MAE == "persistencia_validacao":
        return float(mae_persistencia_validacao), REGRA_LIMITE_MAE
    return float(LIMITE_MAE), "valor fixo em config.py"


def veredito(met_modelo, met_media, met_pers, limite):
    """Regra de sucesso: vencer as duas linhas de base no teste e ficar no limite de MAE."""
    supera_media = met_modelo["MAE"] < met_media["MAE"]
    supera_pers = met_modelo["MAE"] < met_pers["MAE"]
    criterio = None if limite is None else bool(met_modelo["MAE"] <= limite)
    if criterio is None:
        texto = "PENDENTE: LIMITE_MAE ainda não definido pela equipe"
    else:
        aprovado = supera_media and supera_pers and criterio
        texto = ("APROVADO" if aprovado
                 else "NÃO APROVADO (registrar como resultado do experimento)")
    return bool(supera_media), bool(supera_pers), criterio, texto


def ler(nome):
    return pd.read_csv(SPLIT_DIR / f"{nome}.csv", dtype={"cod_ibge": str})


def main(forcar="--forcar" in sys.argv):
    garantir_pastas()
    tr_dev = ler("desenvolvimento_treino")
    va_dev = ler("desenvolvimento_validacao")
    tr_final = ler("final_treino")
    te = ler("teste_final")

    # 1. Linhas de base (somente treino)
    base_media = metricas(va_dev[ALVO], np.full(len(va_dev), tr_dev[ALVO].mean()))
    base_persistencia = metricas(va_dev[ALVO], va_dev["receita_real_lag1"].values)

    # 2. Seleção na validação
    linhas = []
    for nome, modelo in candidatos().items():
        ajustado = clone(modelo).fit(tr_dev[FEATURES], tr_dev[ALVO])
        linhas.append({"modelo": nome, **metricas(va_dev[ALVO], ajustado.predict(va_dev[FEATURES]))})
    linhas.append({"modelo": "Baseline: média do treino", **base_media})
    linhas.append({"modelo": "Baseline: persistência", **base_persistencia})
    tabela_val = pd.DataFrame(linhas).sort_values("MAE").reset_index(drop=True)
    escolhido = tabela_val.loc[~tabela_val["modelo"].str.startswith("Baseline"), "modelo"].iloc[0]

    # 3. Limite de MAE: definido só com a validação (antes de qualquer leitura do teste)
    limite, origem_limite = limite_mae_resolvido(base_persistencia["MAE"])

    # 4. Refit no treino final
    modelo_final = clone(candidatos()[escolhido]).fit(tr_final[FEATURES], tr_final[ALVO])
    joblib.dump(modelo_final, MODELOS_DIR / "modelo_final.joblib")

    # 5. Avaliação de teste: uma única vez
    arq_teste = RELATORIOS_DIR / "avaliacao_teste.json"
    if arq_teste.exists() and not forcar:
        registro = json.loads(arq_teste.read_text(encoding="utf-8"))
        if registro["modelo_escolhido"] != escolhido:
            raise SystemExit(
                f"A seleção mudou ({registro['modelo_escolhido']} → {escolhido}) depois da avaliação de teste. "
                "Não reavalie sem justificativa documentada (use --forcar)."
            )
        met_modelo, met_media, met_pers = registro["modelo"], registro["baseline_media"], registro["baseline_persistencia"]
        print("Avaliação de teste já registrada; reaproveitada (executada uma única vez).")
    else:
        previsao = modelo_final.predict(te[FEATURES])
        met_modelo = metricas(te[ALVO], previsao)
        met_media = metricas(te[ALVO], np.full(len(te), tr_final[ALVO].mean()))
        met_pers = metricas(te[ALVO], te["receita_real_lag1"].values)
        previsoes = te[["cod_ibge", "municipio", "ano", "populacao", ALVO, "receita_real_lag1"]].copy()
        previsoes["previsao"] = previsao
        previsoes["erro"] = previsoes[ALVO] - previsoes["previsao"]
        previsoes["erro_abs"] = previsoes["erro"].abs()
        previsoes["erro_abs_pct"] = previsoes["erro_abs"] / previsoes[ALVO]
        previsoes["faixa_populacional"] = pd.cut(previsoes["populacao"], bins=FAIXAS_POP,
                                                 labels=ROTULOS_FAIXAS, right=False).astype(str)
        previsoes.to_csv(RELATORIOS_DIR / "previsoes_teste.csv", index=False, encoding="utf-8-sig")
        registro = {"avaliado_em": datetime.now().isoformat(timespec="seconds"), "modelo_escolhido": escolhido,
                    "modelo": met_modelo, "baseline_media": met_media, "baseline_persistencia": met_pers}
        print("Avaliação de teste registrada (primeira e única execução).")

    # 6. Veredito, recalculado a partir dos números registrados
    supera_media, supera_pers, criterio, texto = veredito(met_modelo, met_media, met_pers, limite)
    registro.update({
        "modelo_escolhido": escolhido,
        "modelo": met_modelo,
        "baseline_media": met_media,
        "baseline_persistencia": met_pers,
        "supera_media": supera_media,
        "supera_persistencia": supera_pers,
        "limite_mae": limite,
        "limite_mae_regra": origem_limite,
        "criterio_limite": criterio,
        "veredito": texto,
    })
    arq_teste.write_text(json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8")

    tabela_val.to_csv(RELATORIOS_DIR / "metricas_validacao.csv", index=False, encoding="utf-8-sig")
    metricas_geral = {
        "modelo_escolhido": escolhido,
        "alvo": ALVO,
        "atributos": FEATURES,
        "semente": SEMENTE,
        "metrica_principal": "MAE = média de |receita real − previsão|, em reais de 2025",
        "versoes": {"python": sys.version.split()[0], "sklearn": sklearn.__version__,
                    "pandas": pd.__version__, "numpy": np.__version__},
        "validacao": tabela_val.to_dict(orient="records"),
        "teste": registro,
    }
    (RELATORIOS_DIR / "metricas.json").write_text(json.dumps(metricas_geral, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Modelo escolhido pela validação: {escolhido}")
    print(f"Limite de MAE: {limite} ({origem_limite})")
    print(f"Veredito: {texto}")


if __name__ == "__main__":
    main()
