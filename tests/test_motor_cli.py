"""Testes do ponto único de acionamento (mkt_flow_p0/motor.py). Sem rede."""

import json

import pytest

from mkt_flow_p0 import motor, review_flow


def test_descrever_traz_contrato_generos_e_regras(capsys):
    assert motor.main(["descrever"]) == 0
    dados = json.loads(capsys.readouterr().out)
    assert dados["schema"] == "conexo-motor-cli/1"
    assert "review" in dados["generos"]
    assert dados["contratos"]
    assert any("publicad" in r for r in dados["regras"])


def test_review_sem_redacao_nem_geracao_bloqueia(capsys):
    assert motor.main(["review", "--pauta", "p.json", "--saida", "out"]) == 2
    assert json.loads(capsys.readouterr().out)["motivo"].startswith("informe")


def test_review_despacha_para_o_fluxo(monkeypatch):
    recebido = {}

    def falso(argv):
        recebido["argv"] = argv
        return 0

    monkeypatch.setattr(review_flow, "_main_cli", falso)
    assert motor.main(["review", "--pauta", "p.json", "--saida", "out",
                       "--redacao", "r.json"]) == 0
    assert recebido["argv"] == ["--pauta", "p.json", "--output-dir", "out",
                               "--redacao", "r.json"]
    assert motor.main(["review", "--pauta", "p.json", "--saida", "out",
                       "--gerar-redacao"]) == 0
    assert recebido["argv"][-1] == "--gerar-redacao"
