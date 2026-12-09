from __future__ import annotations

import json
import os

import mkt_flow_p0.shopee_credentials as sc


def _arquivo(tmp_path, *, dados=None, modo=0o600):
    caminho = tmp_path / "shopee.json"
    caminho.write_text(json.dumps(dados or {
        "partner_id": "12345", "partner_key": "segredo-teste"}), encoding="utf-8")
    os.chmod(str(caminho), modo)
    return caminho


def test_arquivo_ausente_devolve_none(tmp_path, monkeypatch):
    monkeypatch.setenv(sc.ENV_CAMINHO, str(tmp_path / "inexistente.json"))
    assert sc.carregar() is None


def test_arquivo_valido_devolve_credenciais(tmp_path, monkeypatch):
    caminho = _arquivo(tmp_path)
    monkeypatch.setenv(sc.ENV_CAMINHO, str(caminho))
    assert sc.carregar() == ("12345", "segredo-teste")


def test_permissao_ampla_e_recusada(tmp_path, monkeypatch):
    caminho = _arquivo(tmp_path, modo=0o644)
    monkeypatch.setenv(sc.ENV_CAMINHO, str(caminho))
    monkeypatch.setattr(sc.os, "name", "posix")
    assert sc.carregar() is None


def test_conteudo_invalido_e_recusado(tmp_path, monkeypatch):
    caminho = _arquivo(tmp_path, dados={"partner_id": "abc", "partner_key": ""})
    monkeypatch.setenv(sc.ENV_CAMINHO, str(caminho))
    assert sc.carregar() is None


def test_coletor_usa_arquivo_quando_env_ausente(tmp_path, monkeypatch):
    caminho = _arquivo(tmp_path)
    monkeypatch.setenv(sc.ENV_CAMINHO, str(caminho))
    monkeypatch.delenv("SHOPEE_PARTNER_ID", raising=False)
    monkeypatch.delenv("SHOPEE_PARTNER_KEY", raising=False)
    from mkt_flow_p0.price_collector import _Credenciais
    creds = _Credenciais()
    assert creds.tem_shopee() is True


def test_variavel_de_ambiente_tem_precedencia(tmp_path, monkeypatch):
    caminho = _arquivo(tmp_path)
    monkeypatch.setenv(sc.ENV_CAMINHO, str(caminho))
    monkeypatch.setenv("SHOPEE_PARTNER_ID", "999")
    monkeypatch.setenv("SHOPEE_PARTNER_KEY", "override")
    from mkt_flow_p0.price_collector import _Credenciais
    creds = _Credenciais()
    assert creds.shopee == {"partner_id": "999", "partner_key": "override"}
