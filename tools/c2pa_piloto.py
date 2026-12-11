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

# Certificado autoassinado EC P-256 (piloto local, nao confiavel)
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography import x509
from cryptography.x509.oid import NameOID

chave = OUT / "piloto_private.key"
cert = OUT / "piloto_cert.pem"


def _cert_ok(p: Path) -> bool:
    if not (p.exists() and chave.exists()):
        return False
    try:
        dados = p.read_bytes()
        if dados.count(b"BEGIN CERTIFICATE") < 2:
            return False
        c = x509.load_pem_x509_certificate(dados)
        eku = c.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        return list(eku) == [x509.ExtendedKeyUsageOID.EMAIL_PROTECTION]
    except Exception:
        return False


if not _cert_ok(cert):
    agora = datetime.now(timezone.utc)
    nome_ca = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ConexoTech Pilot CA (nao confiavel)")])
    nome_folha = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ConexoTech Pilot Signer (nao confiavel)")])
    # Raiz CA autoassinada (segundo nivel: o signer recusa certificado autoassinado unico)
    kr = ec.generate_private_key(ec.SECP256R1())
    raiz = (x509.CertificateBuilder()
            .subject_name(nome_ca).issuer_name(nome_ca)
            .public_key(kr.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(agora - timedelta(days=1))
            .not_valid_after(agora + timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(
                digital_signature=True, content_commitment=False,
                key_encipherment=False, data_encipherment=False,
                key_agreement=False, key_cert_sign=True, crl_sign=True,
                encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(kr.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(kr.public_key()), critical=False)
            .sign(kr, hashes.SHA256()))
    # Folha de assinatura (codeSigning) emitida pela raiz
    k = ec.generate_private_key(ec.SECP256R1())
    chave.write_bytes(k.private_bytes(serialization.Encoding.PEM,
                                      serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    folha = (x509.CertificateBuilder()
             .subject_name(nome_folha).issuer_name(nome_ca)
             .public_key(k.public_key())
             .serial_number(x509.random_serial_number())
             .not_valid_before(agora - timedelta(days=1))
             .not_valid_after(agora + timedelta(days=365))
             .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
             .add_extension(x509.KeyUsage(
                 digital_signature=True, content_commitment=True,
                 key_encipherment=False, data_encipherment=False,
                 key_agreement=False, key_cert_sign=False, crl_sign=False,
                 encipher_only=False, decipher_only=False), critical=True)
             .add_extension(x509.ExtendedKeyUsage([
                 x509.ExtendedKeyUsageOID.EMAIL_PROTECTION,
             ]), critical=False)
             .add_extension(x509.SubjectKeyIdentifier.from_public_key(k.public_key()), critical=False)
             .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(kr.public_key()), critical=False)
             .sign(kr, hashes.SHA256()))
    cert.write_bytes(folha.public_bytes(serialization.Encoding.PEM)
                     + raiz.public_bytes(serialization.Encoding.PEM))
    print("Cadeia raiz+folha de piloto gerada em output/c2pa_piloto/ (fora do Git)")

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
settings.write_text(
    "version = 1\n"
    "[signer.local]\n"
    f"private_key = {json.dumps(chave.read_text(encoding='utf-8'))}\n"
    f"sign_cert = {json.dumps(cert.read_text(encoding='utf-8'))}\n"
    'alg = "es256"\n', encoding="utf-8")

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
signer_usado = "cadeia propria (raiz+folha de piloto)"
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
