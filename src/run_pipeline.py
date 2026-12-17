"""Executa todo o pipeline, do dado bruto ao site, em uma única ordem.

Uso (a partir da raiz do projeto):
    python src/run_pipeline.py
"""
import subprocess
import sys
import time
from pathlib import Path

ETAPAS = [
    "01_ingestao.py",
    "02_limpeza.py",
    "03_integracao.py",
    "04_atributos.py",
    "05_split.py",
    "06_modelagem.py",
    "08_incerteza.py",
    "07_exportar_site.py",
]


def main():
    pasta = Path(__file__).resolve().parent
    inicio = time.time()
    for etapa in ETAPAS:
        print(f"\n=== {etapa} ===")
        subprocess.run([sys.executable, str(pasta / etapa)], check=True)
    print(f"\nPipeline concluído em {time.time() - inicio:.1f} s.")


if __name__ == "__main__":
    main()
