"""Etapa 5 · Separação temporal.

Remove linhas sem alvo ou sem atributo (contando-as, sem imputar) e separa as
partições por exercício. O teste de 2025 é guardado com hash próprio.
"""
import hashlib
import json

import pandas as pd

from config import (ALVO, ANOS_TREINO_DESENV, ANOS_TREINO_FINAL, ANO_TESTE, ANO_VALIDACAO,
                    FEATURES, FEATURES_DIR, RELATORIOS_DIR, SPLIT_DIR, garantir_pastas)


def main():
    garantir_pastas()
    df = pd.read_csv(FEATURES_DIR / "base_features.csv", dtype={"cod_ibge": str})

    antes = df.groupby("ano").size()
    modelo = df.dropna(subset=FEATURES + [ALVO]).copy()
    depois = modelo.groupby("ano").size()

    particoes = {
        "desenvolvimento_treino": modelo[modelo["ano"].isin(ANOS_TREINO_DESENV)],
        "desenvolvimento_validacao": modelo[modelo["ano"] == ANO_VALIDACAO],
        "final_treino": modelo[modelo["ano"].isin(ANOS_TREINO_FINAL)],
        "teste_final": modelo[modelo["ano"] == ANO_TESTE],
    }
    assert not set(particoes["final_treino"]["ano"]) & {ANO_TESTE}, "Teste contaminado pelo treino."

    for nome, parte in particoes.items():
        parte.to_csv(SPLIT_DIR / f"{nome}.csv", index=False, encoding="utf-8-sig")

    hash_teste = hashlib.sha256(
        particoes["teste_final"].to_csv(index=False).encode("utf-8")
    ).hexdigest()

    resumo = {
        "linhas_antes_da_remocao": {int(k): int(v) for k, v in antes.items()},
        "linhas_apos_remocao": {int(k): int(v) for k, v in depois.items()},
        "particoes": {nome: {"linhas": len(p), "anos": sorted(map(int, p["ano"].unique()))}
                      for nome, p in particoes.items()},
        "sha256_conjunto_teste": hash_teste,
    }
    (RELATORIOS_DIR / "split.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Separação OK:", {k: v["linhas"] for k, v in resumo["particoes"].items()})


if __name__ == "__main__":
    main()
