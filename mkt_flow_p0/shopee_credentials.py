"""Credenciais Shopee duráveis em arquivo privado do executor.

Motivo: o preflight pedia App ID e senha toda vez. O proprietario autorizou
guardar as duas chaves num arquivo privado na Hostinger, fora do repositorio,
do public_html e do Git. Variaveis de ambiente continuam tendo precedencia.

Regras:
- nunca imprime, loga ou devolve chave alem do proprio chamador autorizado;
- arquivo com permissao ampla (grupo/outros) e recusado;
- arquivo ausente, invalido ou ilegivel => nenhuma credencial (fail closed);
- compativel com Python 3.6.8 do executor SSH.
"""
import json
import os
import stat
from pathlib import Path

PADRAO = Path.home() / ".local" / "share" / "mkt-rss" / "shopee.json"
ENV_CAMINHO = "SHOPEE_CREDENTIALS_FILE"


def caminho_arquivo():
    """Caminho configurado ou o padrao privado do executor."""
    valor = os.getenv(ENV_CAMINHO, "").strip()
    return Path(valor).expanduser() if valor else PADRAO


def permissao_segura(caminho):
    """Em POSIX, recusa arquivo legivel por grupo ou outros."""
    if os.name != "posix":
        return True
    try:
        modo = caminho.stat().st_mode
    except OSError:
        return False
    return not bool(modo & (stat.S_IRWXG | stat.S_IRWXO))


def carregar():
    """Retorna (partner_id, partner_key) ou None. Nunca registra valores."""
    try:
        caminho = caminho_arquivo()
        if not caminho.is_file() or not permissao_segura(caminho):
            return None
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(dados, dict):
            return None
        pid = str(dados.get("partner_id", "")).strip()
        chave = str(dados.get("partner_key", "")).strip()
        if not pid.isdecimal() or not chave:
            return None
        return pid, chave
    except (OSError, ValueError, TypeError):
        return None
