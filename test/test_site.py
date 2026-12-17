"""Testes do site: o dashboard lê os dados certos e o índice redireciona para ele."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"


def test_index_redireciona_para_dashboard():
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    assert 'http-equiv="refresh"' in html
    assert "dashboard.html" in html


def test_dashboard_carrega_dados_js():
    html = (DOCS / "dashboard.html").read_text(encoding="utf-8")
    assert 'src="dados.js"' in html
    assert "window.DADOS" in (DOCS / "dados.js").read_text(encoding="utf-8")


def test_dados_json_tem_223_municipios():
    dados = json.loads((DOCS / "dados.json").read_text(encoding="utf-8"))
    assert len(dados["municipios"]) == 223


def test_codigos_municipais_unicos():
    dados = json.loads((DOCS / "dados.json").read_text(encoding="utf-8"))
    codigos = [m["cod"] for m in dados["municipios"]]
    assert len(codigos) == len(set(codigos))


def test_dados_js_sem_edicao_manual():
    html = (DOCS / "dashboard.html").read_text(encoding="utf-8")
    assert "// ok" not in (DOCS / "dados.js").read_text(encoding="utf-8")
