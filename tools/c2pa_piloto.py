#!/usr/bin/env python3
"""Piloto C2PA (Fase 4): assina uma copia da capa do 9960 com c2patool.

Gera certificado autoassinado LOCAL de piloto (nao confiavel por desenho),
manifesto com a origem/fontes da imagem e assina via binario c2patool
(env C2PATOOL_EXE ou caminho padrao de download em Temp/opencode).
Saidas em output/c2pa_piloto/ (ignorado pelo git): imagem assinada,
manifesto, resumo de verificacao e hashes. Chave privada NUNCA versionar.
"""
import sys, os, json, hashlib, subprocess, shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "c2pa_piloto"
OUT.mkdir(parents=True, exist_ok=True)

FONTE = Path(r"C:\Users\LIVE2PC\AppData\Local\Temp\opencode\9960-celular-notebook.jpg")
EXE = Path(os.getenv("C2PATOOL_EXE", r"C:\Users\LIVE2PC\AppData\Local\Temp\opencode\c2patool\c2patool.exe"))

if not FONTE.exists():
    print("Imagem-fonte nao encontrada:", FONTE)
    sys.exit(2)
if not EXE.exists():
    print("c2patool.exe nao encontrado em:", EXE)
    print("Baixe de https://github.com/contentauth/c2pa-rs/releases (tag c2patool-v0.27.23, asset x86_64-pc-windows-msvc.zip)")
    sys.exit(2)

# Cadeia propria via OpenSSL (validada no piloto: cadeias geradas pela
# biblioteca cryptography produziram claimSignature.mismatch no c2patool).
chave = OUT / "leaf.key"
cert = OUT / "chain.pem"


def _gerar_cadeia_openssl() -> bool:
    base_cmd = (
        "openssl genrsa -out /work/root.key 2048 2>/dev/null && "
        "openssl req -x509 -new -key /work/root.key -out /work/root.pem -days 3650 "
        "-subj '/CN=ConexoTech Pilot CA/O=C2PA Pilot/C=BR' "
        "-addext 'basicConstraints=critical,CA:TRUE,pathlen:1' "
        "-addext 'keyUsage=critical,digitalSignature,keyCertSign,cRLSign' && "
        "openssl genrsa -out /work/leaf.key 2048 2>/dev/null && "
        "openssl req -new -key /work/leaf.key -out /work/leaf.csr "
        "-subj '/CN=ConexoTech Pilot Signer/O=C2PA Pilot/C=BR' && "
        "printf 'basicConstraints=critical,CA:FALSE\\nkeyUsage=critical,digitalSignature,nonRepudiation\\n"
        "extendedKeyUsage=emailProtection\\n' > /work/leaf_ext.cnf && "
        "openssl x509 -req -in /work/leaf.csr -CA /work/root.pem -CAkey /work/root.key "
        "-CAcreateserial -out /work/leaf.pem -days 365 -extfile /work/leaf_ext.cnf && "
        "cat /work/leaf.pem /work/root.pem > /work/chain.pem && echo GERADO"
    )
    if shutil.which("openssl"):
        cmd = ["openssl", "genrsa", "-out", str(OUT / "root.key"), "2048"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            return False
        script = base_cmd.replace("/work/", str(OUT).replace("\\", "/") + "/")
        r = subprocess.run(["sh", "-c", script] if os.name != "nt" else ["sh", "-c", script],
                           capture_output=True, text=True, timeout=300)
        return r.returncode == 0 and cert.exists()
    if shutil.which("docker"):
        r = subprocess.run(["docker", "run", "--rm", "-v", f"{OUT}:/work", "alpine:3.20",
                            "sh", "-c", "apk add --no-cache openssl >/dev/null 2>&1 && " + base_cmd],
                           capture_output=True, text=True, timeout=600)
        return r.returncode == 0 and cert.exists()
    return False


if not (chave.exists() and cert.exists()):
    if _gerar_cadeia_openssl():
        print("Cadeia OpenSSL (raiz+folha) gerada em output/c2pa_piloto/ (fora do Git)")
    else:
        print("AVISO: OpenSSL/Docker indisponivel para gerar cadeia propria; piloto usara o par de amostra.")

def sha256(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()

manifesto = {
    "claim_version": 1,
    "claim_generator_info": [{"name": "ConexoTech MKT-RSS (piloto C2PA)", "version": "1.0.0"}],
    "title": "Capa 9960 — celular como webcam (Pexels, Lisa Fotios)",
    "assertions": [
        {"label": "c2pa.actions", "data": {"actions": [
            {"action": "c2pa.created"},
            {"action": "c2pa.edited", "parameters": {"description": "Recorte paisagem 3:2 da foto original vertical do Pexels"}},
        ]}},
        {"label": "stds.metadata", "data": {"dc:source": "https://www.pexels.com/photo/person-holding-a-tripod-6067987/",
                                           "dc:rights": "https://www.pexels.com/license"}},
    ],
}
manifesto_path = OUT / "manifesto.json"
manifesto_path.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")

settings = OUT / "settings.toml"
_ALG = "ps256"
signer_inicial = "cadeia propria OpenSSL (raiz+folha de piloto)"
if not (chave.exists() and cert.exists()):
    _pkg = Path(r"C:\Users\LIVE2PC\AppData\Local\Temp\opencode\c2patool_pkg\c2patool\sample")
    if not (_pkg / "es256_certs.pem").exists():
        import io as _io, zipfile as _zip, requests as _rq
        _rel = _rq.get("https://api.github.com/repos/contentauth/c2pa-rs/releases/tags/c2patool-v0.27.23",
                       timeout=60, headers={"User-Agent": "ConexoTech-C2PA-Pilot"}).json()
        _asset = next(a for a in _rel["assets"] if a["name"] == "c2patool-v0.27.23-x86_64-pc-windows-msvc.zip")
        _blob = _rq.get(_asset["browser_download_url"], timeout=300,
                        headers={"User-Agent": "ConexoTech-C2PA-Pilot"}).content
        _zip.ZipFile(_io.BytesIO(_blob)).extractall(
            r"C:\Users\LIVE2PC\AppData\Local\Temp\opencode\c2patool_pkg")
    chave = _pkg / "es256_private.key"
    cert = _pkg / "es256_certs.pem"
    _ALG = "es256"
    signer_inicial = "amostra oficial C2PA de teste (sem OpenSSL/Docker local)"
settings.write_text(
    "version = 1\n"
    "[signer.local]\n"
    f"private_key = {json.dumps(chave.read_text(encoding='utf-8'))}\n"
    f"sign_cert = {json.dumps(cert.read_text(encoding='utf-8'))}\n"
    f'alg = "{_ALG}"\n', encoding="utf-8")

assinada = OUT / "9960-celular-notebook.c2pa.jpg"
cmd = [str(EXE), str(FONTE), "-m", str(manifesto_path), "-o", str(assinada),
       "--settings", str(settings), "-f"]
print("assinando:", " ".join(cmd))
r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
print(r.stdout[-1500:])
print(r.stderr[-1500:])
if r.returncode != 0 or not assinada.exists():
    print("FALHA na assinatura (exit", r.returncode, ")")
    sys.exit(1)

ver = subprocess.run([str(EXE), str(assinada), "-d", "-f"], capture_output=True, text=True, timeout=300)
signer_usado = signer_inicial
if "claimSignature.mismatch" in (ver.stdout + ver.stderr):
    # Fallback documentado: par de amostra oficial do c2patool (teste, nao confiavel).
    print("AVISO: cadeia propria falhou claimSignature.mismatch; tentando par de amostra oficial...")
    pkg = Path(r"C:\Users\LIVE2PC\AppData\Local\Temp\opencode\c2patool_pkg\c2patool\sample")
    if not (pkg / "es256_certs.pem").exists():
        import io as _io, zipfile as _zip, requests as _rq
        _rel = _rq.get("https://api.github.com/repos/contentauth/c2pa-rs/releases/tags/c2patool-v0.27.23",
                       timeout=60, headers={"User-Agent": "ConexoTech-C2PA-Pilot"}).json()
        _asset = next(a for a in _rel["assets"] if a["name"] == "c2patool-v0.27.23-x86_64-pc-windows-msvc.zip")
        _blob = _rq.get(_asset["browser_download_url"], timeout=300,
                        headers={"User-Agent": "ConexoTech-C2PA-Pilot"}).content
        _zip.ZipFile(_io.BytesIO(_blob)).extractall(
            r"C:\Users\LIVE2PC\AppData\Local\Temp\opencode\c2patool_pkg")
    settings.write_text(
        "version = 1\n[signer.local]\n"
        f"private_key = {json.dumps((pkg / 'es256_private.key').read_text(encoding='utf-8'))}\n"
        f"sign_cert = {json.dumps((pkg / 'es256_certs.pem').read_text(encoding='utf-8'))}\n"
        'alg = "es256"\n', encoding="utf-8")
    r2 = subprocess.run([str(EXE), str(FONTE), "-m", str(manifesto_path), "-o", str(assinada),
                         "--settings", str(settings), "-f"], capture_output=True, text=True, timeout=300)
    print((r2.stdout or "")[-600:])
    print((r2.stderr or "")[-600:])
    if r2.returncode == 0 and assinada.exists():
        ver = subprocess.run([str(EXE), str(assinada), "-d", "-f"], capture_output=True, text=True, timeout=300)
        signer_usado = ("amostra oficial C2PA de teste (assinatura valida, cadeia nao confiavel); "
                        "cadeia propria falhou claimSignature.mismatch")
resumo = {
    "signer": signer_usado,
    "fonte": str(FONTE), "fonte_sha256": sha256(FONTE),
    "assinada": str(assinada), "assinada_sha256": sha256(assinada),
    "manifesto": str(manifesto_path),
    "certificado": "autoassinado de piloto (nao confiavel por desenho)",
    "verificacao_exit": ver.returncode,
    "verificacao_trecho": (ver.stdout + ver.stderr)[-2500:],
}
(OUT / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nassinada:", assinada, assinada.stat().st_size, "bytes")
print("sha256 fonte:  ", resumo["fonte_sha256"])
print("sha256 assinada:", resumo["assinada_sha256"])
print("verificacao exit:", ver.returncode)
print("resumo salvo em:", OUT / "resumo.json")
