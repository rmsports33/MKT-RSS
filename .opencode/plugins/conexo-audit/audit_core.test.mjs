// Testes do núcleo de auditoria: node --test .opencode/plugins/conexo-audit
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {
  analisarMarcas,
  appendRecord,
  canonical,
  categorizarFerramenta,
  hashCorpo,
  readChainState,
  resumirPrompt,
  sha256,
  summarizeToolInput,
  verifyChainLines,
} from "./audit_core.mjs";

function dirTemp() {
  return fs.mkdtempSync(path.join(os.tmpdir(), "conexo-audit-"));
}

test("canonical é determinístico independente da ordem das chaves", () => {
  assert.equal(canonical({ b: 2, a: [true, null] }), canonical({ a: [true, null], b: 2 }));
  assert.equal(canonical({ b: 2, a: 1 }), '{"a":1,"b":2}');
  assert.throws(() => canonical({ x: undefined }), /valor_nao_serializavel/);
});

test("hashCorpo ignora espaço em branco à direita e é sha256 do texto", () => {
  const esperado = sha256("corpo editorial");
  assert.equal(hashCorpo("corpo editorial\n\n  "), esperado);
  assert.equal(hashCorpo("corpo editorial"), esperado);
  assert.notEqual(hashCorpo("outro corpo"), esperado);
});

test("analisarMarcas confere hash declarado contra o corpo sem a marca", () => {
  const corpo = "# Título\n\nTexto.";
  const manifesto = { content_sha256: hashCorpo(corpo), version_sha256: "a".repeat(64) };
  const texto = corpo + "\n<!-- cxeg-package:v1:" + JSON.stringify(manifesto) + " -->";
  const marcas = analisarMarcas(texto);
  assert.equal(marcas.length, 1);
  assert.equal(marcas[0].declarado, manifesto.content_sha256);
  assert.equal(marcas[0].calculado, hashCorpo(corpo));
  assert.equal(marcas[0].confere, true);
  assert.equal(marcas[0].manifesto.content_sha256, manifesto.content_sha256);
});

test("analisarMarcas detecta corpo adulterado e manifesto inválido", () => {
  const corpo = "Texto aprovado.";
  const texto = corpo + " adulterado\n<!-- cxeg-package:v1:" + JSON.stringify({ content_sha256: hashCorpo(corpo) }) + " -->";
  assert.equal(analisarMarcas(texto)[0].confere, false);
  const invalido = "corpo\n<!-- cxeg-package:v1:{nao-json} -->";
  const marca = analisarMarcas(invalido)[0];
  assert.equal(marca.erro, "manifesto_invalido");
  assert.equal(marca.confere, false);
});

test("summarizeToolInput nunca grava texto bruto", () => {
  const resumo = summarizeToolInput("wordpress_create_post", {
    content: "SEGREDO-NÃO-GRAVAR sk-segredo123",
    post_id: 9769,
    nested: { titulo: "Outro texto sensível" },
  });
  const serializado = JSON.stringify(resumo);
  assert.ok(!serializado.includes("SEGREDO"));
  assert.ok(!serializado.includes("sk-segredo123"));
  assert.ok(!serializado.includes("Outro texto"));
  assert.equal(resumo.input_keys.includes("content"), true);
  assert.match(resumo.input_sha256, /^[0-9a-f]{64}$/);
  assert.equal(resumo.args.campos.post_id, 9769);
});

test("categorização de ferramentas é heurística e explícita", () => {
  assert.equal(categorizarFerramenta("wordpress_create_post"), "wp_write");
  assert.equal(categorizarFerramenta("wp_get_posts"), "wp_read");
  assert.equal(categorizarFerramenta("bash"), "shell");
  assert.equal(categorizarFerramenta("github_create_issue"), "github");
  assert.equal(categorizarFerramenta("read"), "read");
  assert.equal(categorizarFerramenta("qualquer"), "other");
});

test("cadeia de auditoria detecta adulteração e continua após reabrir", () => {
  const dir = dirTemp();
  const arquivo = path.join(dir, "sessao.jsonl");
  let estado = { chain: "GENESIS", seq: 0 };
  for (let i = 0; i < 3; i++) {
    estado = appendRecord(arquivo, { ts: "2026-12-15T10:00:0" + i + "Z", session_id: "ses_x", kind: "tool", data: { n: i } }, estado);
  }
  const linhas = fs.readFileSync(arquivo, "utf8").trim().split("\n");
  assert.equal(verifyChainLines(linhas).ok, true);

  // Reabrir continua a cadeia a partir do último registro.
  const lido = readChainState(arquivo);
  assert.equal(lido.status, "ok");
  assert.equal(lido.seq, 3);
  appendRecord(arquivo, { ts: "2026-12-15T10:00:09Z", session_id: "ses_x", kind: "tool", data: {} }, { chain: lido.chain, seq: lido.seq });
  assert.equal(verifyChainLines(fs.readFileSync(arquivo, "utf8").trim().split("\n")).ok, true);

  // Adulterar o meio quebra elo ou hash.
  const adulteradas = [...linhas];
  const rec = JSON.parse(adulteradas[1]);
  rec.data.n = 99;
  adulteradas[1] = JSON.stringify(rec);
  const resultado = verifyChainLines(adulteradas);
  assert.equal(resultado.ok, false);
  assert.ok(resultado.erros.some((e) => e.includes("hash_divergente")));
});

test("readChainState identifica arquivo corrompido sem apagar evidência", () => {
  const dir = dirTemp();
  const arquivo = path.join(dir, "sessao.jsonl");
  fs.writeFileSync(arquivo, "{linha invalida}\n", "utf8");
  assert.equal(readChainState(arquivo).status, "corrompido");
});

test("resumirPrompt guarda só hash e tamanho", () => {
  const resumo = resumirPrompt({
    sessionID: "ses_x",
    agent: "build",
    delivery: "steer",
    metadata: { fonte: "teste" },
    prompt: {
      text: "conteúdo confidencial do pedido",
      files: [{ uri: "file:///C:/segredo.txt" }],
    },
  });
  const serializado = JSON.stringify(resumo);
  assert.ok(!serializado.includes("confidencial"));
  assert.ok(!serializado.includes("segredo.txt"));
  assert.equal(resumo.text_len, 31);
  assert.match(resumo.text_sha256, /^[0-9a-f]{64}$/);
  assert.equal(resumo.files_count, 1);
  assert.deepEqual(resumo.metadata_keys, ["fonte"]);
});
