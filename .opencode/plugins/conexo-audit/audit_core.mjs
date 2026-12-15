// Núcleo puro do plugin conexo-audit: funções testáveis sem OpenCode.
//
// Regra de privacidade: nada de texto bruto (prompt, argumento de ferramenta,
// corpo de artigo) é gravado. Só entram hashes, tamanhos, nomes de campo
// saneados e o manifesto cxeg-package (que já é público no artigo).
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

export const SCHEMA = "conexo-audit/1";
export const CHAIN_GENESIS = "GENESIS";
export const MARKER_PATTERN = /<!--\s*cxeg-package:v1:(\{[^\r\n<>]*\})\s*-->/;

const CHAVE_SEGURA = /^[A-Za-z0-9_.-]{1,64}$/;
const VALOR_SEGURO = /^[A-Za-z0-9._:/#@-]{1,120}$/;
const STATUS_CURTO = /^[A-Za-z_]{1,16}$/;
const SHA256_HEX = /^[0-9a-f]{64}$/;

export function sha256(texto) {
  return createHash("sha256").update(String(texto), "utf8").digest("hex");
}

// Ordena por code point, como json.dumps(sort_keys=True) do Python.
function compararCodePoints(a, b) {
  const A = Array.from(a);
  const B = Array.from(b);
  const n = Math.min(A.length, B.length);
  for (let i = 0; i < n; i++) {
    const ca = A[i].codePointAt(0);
    const cb = B[i].codePointAt(0);
    if (ca !== cb) return ca - cb;
  }
  return A.length - B.length;
}

// JSON canônico determinístico: mesmas chaves, mesma ordem, mesmo separador.
// O verificador Python reproduz isto com json.dumps(sort_keys=True,
// separators=(",", ":"), ensure_ascii=False).
export function canonical(valor) {
  if (valor === null) return "null";
  const tipo = typeof valor;
  if (tipo === "boolean") return valor ? "true" : "false";
  if (tipo === "number") {
    if (!Number.isFinite(valor)) throw new TypeError("numero_invalido");
    if (!Number.isInteger(valor)) throw new TypeError("apenas_inteiros_sao_portaveis");
    return JSON.stringify(valor);
  }
  if (tipo === "string") return JSON.stringify(valor);
  if (Array.isArray(valor)) return "[" + valor.map(canonical).join(",") + "]";
  if (tipo === "object") {
    const chaves = Object.keys(valor).sort(compararCodePoints);
    return "{" + chaves.map((k) => JSON.stringify(k) + ":" + canonical(valor[k])).join(",") + "}";
  }
  throw new TypeError("valor_nao_serializavel");
}

// Mesmo contrato de editorial_provenance.hash_corpo: sha256 do corpo sem a
// marca e sem espaços à direita. O rstrip do Python e o trimEnd do JS cobrem
// o mesmo conjunto de espaço em branco para conteúdo editorial.
export function hashCorpo(markdown) {
  return sha256(String(markdown).replace(/\s+$/u, ""));
}

function chaveSanitizada(chave) {
  const texto = String(chave);
  return CHAVE_SEGURA.test(texto) ? texto : "sha256:" + sha256(texto);
}

function valorSeguro(valor) {
  if (typeof valor !== "string" || !VALOR_SEGURO.test(valor)) return null;
  return valor.slice(0, 120);
}

function resumoManifesto(manifesto) {
  if (!manifesto || typeof manifesto !== "object") return null;
  const modulos = {};
  const entrada = manifesto.modules;
  if (entrada && typeof entrada === "object") {
    for (const [nome, status] of Object.entries(entrada).slice(0, 10)) {
      if (!CHAVE_SEGURA.test(nome)) continue;
      if (typeof status === "string" && STATUS_CURTO.test(status)) modulos[nome] = status;
    }
  }
  const status = (v) => (typeof v === "string" && STATUS_CURTO.test(v) ? v : null);
  return {
    content_sha256: typeof manifesto.content_sha256 === "string" && SHA256_HEX.test(manifesto.content_sha256)
      ? manifesto.content_sha256 : null,
    version_sha256: typeof manifesto.version_sha256 === "string" && SHA256_HEX.test(manifesto.version_sha256)
      ? manifesto.version_sha256 : null,
    modules: modulos,
    voice_status: status(manifesto.voice_status),
    substance_status: status(manifesto.substance_status),
    image_rights_confirmed: manifesto.image_rights_confirmed === true,
  };
}

// Analisa marcas cxeg-package encontradas em um texto exato. O hash é
// recalculado sobre o texto sem a marca, igual ao Gate do WordPress.
export function analisarMarcas(texto) {
  const resultados = [];
  if (typeof texto !== "string" || !texto.includes("cxeg-package:v1:")) return resultados;
  const todas = new RegExp(MARKER_PATTERN.source, "g");
  const limpo = texto.replace(todas, "");
  const calculado = hashCorpo(limpo);
  const iterador = new RegExp(MARKER_PATTERN.source, "g");
  let achado;
  while ((achado = iterador.exec(texto)) !== null && resultados.length < 5) {
    let manifesto = null;
    let erro = null;
    try {
      manifesto = JSON.parse(achado[1]);
    } catch {
      erro = "manifesto_invalido";
    }
    const declarado = manifesto && typeof manifesto.content_sha256 === "string"
      ? manifesto.content_sha256 : null;
    resultados.push({
      declarado,
      calculado,
      confere: declarado !== null && declarado === calculado,
      erro,
      manifesto: resumoManifesto(manifesto),
    });
  }
  return resultados;
}

// Percorre um valor JSON coletando strings com marca, sem guardar o texto.
export function coletarMarcas(valor, limite = 300) {
  const marcas = [];
  const vistos = new Set();
  let nos = 0;
  const pilha = [valor];
  while (pilha.length && nos < limite && marcas.length < 5) {
    const atual = pilha.pop();
    nos += 1;
    if (typeof atual === "string") {
      if (!atual.includes("cxeg-package:v1:")) continue;
      for (const marca of analisarMarcas(atual)) {
        const chave = [marca.declarado, marca.calculado, marca.erro].join("|");
        if (vistos.has(chave)) continue;
        vistos.add(chave);
        marcas.push(marca);
      }
    } else if (Array.isArray(atual)) {
      for (const item of atual) pilha.push(item);
    } else if (atual && typeof atual === "object") {
      for (const item of Object.values(atual)) pilha.push(item);
    }
  }
  return marcas;
}

// Representação segura de um valor arbitrário: strings viram tamanho + hash,
// números/booleanos curtos permanecem só quando são identificadores.
export function redigir(valor, chave = "", profundidade = 0) {
  if (valor === null) return null;
  const tipo = typeof valor;
  if (tipo === "boolean") return valor;
  if (tipo === "number") return Number.isFinite(valor) ? valor : null;
  if (tipo === "string") {
    const seguro = /(^|_)(id|ids|count|limit|status|type|kind|name|agent|model|provider|tool)$/i.test(chave)
      || ["agent", "model", "providerID", "modelID", "delivery"].includes(chave);
    if (seguro && VALOR_SEGURO.test(valor)) return valor.slice(0, 120);
    return { tipo: "string", len: valor.length, sha256: sha256(valor) };
  }
  if (profundidade >= 4) return { tipo: "truncado" };
  if (Array.isArray(valor)) return { tipo: "array", len: valor.length };
  if (tipo === "object") {
    const entradas = Object.entries(valor).slice(0, 50);
    const campos = {};
    for (const [k, v] of entradas) {
      if (typeof v === "boolean") campos[k] = v;
      else if (typeof v === "number" && /(^|_)(id|ids|count|limit)$/i.test(k) && Number.isFinite(v)) campos[k] = v;
    }
    const saida = { tipo: "object", chaves: entradas.map(([k]) => chaveSanitizada(k)) };
    if (Object.keys(campos).length) saida.campos = campos;
    return saida;
  }
  return { tipo };
}

export function categorizarFerramenta(nome) {
  const n = String(nome || "").toLowerCase();
  if (/wp_|wordpress/.test(n)) {
    const escrita = /(^|_)(create|update|edit|publish|delete|remove|upload|insert|save|set)(_|$)/.test(n);
    return escrita ? "wp_write" : "wp_read";
  }
  if (/bash|shell|terminal|exec|command/.test(n)) return "shell";
  if (/github|(^|_)gh_/.test(n)) return "github";
  if (/read|get|list|search|find|grep|glob/.test(n)) return "read";
  return "other";
}

export function summarizeToolInput(nomeFerramenta, entrada) {
  const ferramenta = valorSeguro(String(nomeFerramenta || "")) || "unknown";
  let digest = null;
  try {
    digest = sha256(canonical(entrada ?? null));
  } catch {
    digest = null;
  }
  const chaves = entrada && typeof entrada === "object" && !Array.isArray(entrada)
    ? Object.keys(entrada).slice(0, 50).map(chaveSanitizada) : [];
  return {
    tool: ferramenta,
    category: categorizarFerramenta(ferramenta),
    input_sha256: digest,
    input_keys: chaves,
    args: redigir(entrada, "", 0),
    package_markers: coletarMarcas(entrada),
  };
}

export function resumirPrompt(evento) {
  const prompt = evento && evento.prompt ? evento.prompt : {};
  const texto = typeof prompt.text === "string" ? prompt.text : "";
  const arquivos = Array.isArray(prompt.files) ? prompt.files : [];
  return {
    agent: valorSeguro(evento && evento.agent),
    delivery: valorSeguro(prompt.delivery || (evento && evento.delivery)),
    text_len: texto.length,
    text_sha256: texto ? sha256(texto) : null,
    files_count: arquivos.length,
    files: arquivos.slice(0, 20).map((f) => {
      const uri = String((f && f.uri) || f || "");
      return { uri_len: uri.length, uri_sha256: sha256(uri) };
    }),
    metadata_keys: evento && evento.metadata && typeof evento.metadata === "object"
      ? Object.keys(evento.metadata).slice(0, 20).map(chaveSanitizada) : [],
  };
}

export function sanitizarIdSessao(id) {
  const texto = String(id || "").trim();
  if (!texto) return "sem-sessao";
  if (/^[A-Za-z0-9_-]{1,80}$/.test(texto)) return texto;
  return "ses-" + sha256(texto).slice(0, 24);
}

// chain = sha256(canonical(registro sem o campo chain)).
export function chainHash(registro) {
  const semChain = {};
  for (const [k, v] of Object.entries(registro)) if (k !== "chain") semChain[k] = v;
  return sha256(canonical(semChain));
}

export function readChainState(arquivo) {
  if (!fs.existsSync(arquivo)) return { status: "vazio", chain: CHAIN_GENESIS, seq: 0 };
  const linhas = fs.readFileSync(arquivo, "utf8").split(/\r?\n/).filter((l) => l.trim());
  if (linhas.length === 0) return { status: "vazio", chain: CHAIN_GENESIS, seq: 0 };
  try {
    const rec = JSON.parse(linhas[linhas.length - 1]);
    if (typeof rec.chain === "string" && Number.isInteger(rec.seq)) {
      return { status: "ok", chain: rec.chain, seq: rec.seq };
    }
  } catch {
    // cai no corrompido
  }
  return { status: "corrompido" };
}

// Acrescenta um registro encadeado e devolve o novo estado da cadeia.
export function appendRecord(arquivo, dados, estado) {
  const base = {
    ...dados,
    schema: SCHEMA,
    seq: estado.seq + 1,
    prev_chain: estado.chain,
  };
  const registro = { ...base, chain: chainHash(base) };
  fs.mkdirSync(path.dirname(arquivo), { recursive: true });
  fs.appendFileSync(arquivo, canonical(registro) + "\n", "utf8");
  return { chain: registro.chain, seq: registro.seq };
}

export function verifyChainLines(linhas) {
  const erros = [];
  const registros = [];
  let prev = CHAIN_GENESIS;
  let seq = 0;
  linhas.forEach((linha, indice) => {
    if (!String(linha).trim()) return;
    const numero = indice + 1;
    let rec;
    try {
      rec = JSON.parse(linha);
    } catch {
      erros.push("linha " + numero + ": json_invalido");
      return;
    }
    if (!rec || typeof rec !== "object") {
      erros.push("linha " + numero + ": registro_invalido");
      return;
    }
    if (rec.schema !== SCHEMA) erros.push("linha " + numero + ": schema_invalido");
    if (rec.seq !== seq + 1) erros.push("linha " + numero + ": sequencia_quebrada");
    if (rec.prev_chain !== prev) erros.push("linha " + numero + ": elo_quebrado");
    let esperado = null;
    try {
      esperado = chainHash(rec);
    } catch {
      erros.push("linha " + numero + ": registro_nao_canonico");
    }
    if (rec.chain !== esperado) erros.push("linha " + numero + ": hash_divergente");
    prev = rec.chain;
    seq = rec.seq;
    registros.push(rec);
  });
  return { ok: erros.length === 0, total: registros.length, erros, registros };
}
