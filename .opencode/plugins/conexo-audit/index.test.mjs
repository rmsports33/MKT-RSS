// Teste de fumaça do plugin completo com um contexto OpenCode falso:
// registra um evento de ferramenta e um de prompt, depois valida a cadeia.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { hashCorpo, verifyChainLines } from "./audit_core.mjs";

test("setup registra ferramenta e prompt sem texto bruto na cadeia", async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "conexo-audit-plugin-"));
  const auditDir = path.join(dir, "auditoria");
  const anterior = process.env.CONEXO_AUDIT_DIR;
  process.env.CONEXO_AUDIT_DIR = auditDir;
  try {
    const { default: plugin } = await import("./index.js");
    assert.equal(plugin.id, "conexo-audit");
    const handlers = {};
    const ctx = {
      directory: dir,
      tool: {
        hook: async (nome, cb) => {
          handlers[nome] = cb;
          return { dispose: async () => {} };
        },
      },
      session: {
        hook: async (nome, cb) => {
          handlers[nome] = cb;
          return { dispose: async () => {} };
        },
      },
    };
    const limpar = await plugin.setup(ctx);

    const corpo = "Corpo aprovado.";
    const marca = "<!-- cxeg-package:v1:" + JSON.stringify({ content_sha256: hashCorpo(corpo) }) + " -->";
    handlers["execute.before"]({
      tool: "wordpress_create_post",
      sessionID: "ses_fake",
      input: { content: corpo + "\n" + marca, post_id: 7, segredo: "NÃO-GRAVAR" },
    });
    handlers.prompt({
      sessionID: "ses_fake",
      agent: "build",
      prompt: { text: "pedido confidencial", files: [] },
    });

    const arquivos = fs.readdirSync(auditDir).filter((f) => f.endsWith(".jsonl"));
    assert.equal(arquivos.length, 1);
    const linhas = fs.readFileSync(path.join(auditDir, arquivos[0]), "utf8").trim().split("\n");
    const verificacao = verifyChainLines(linhas);
    assert.equal(verificacao.ok, true);
    assert.equal(verificacao.total, 2);
    const bruto = linhas.join("\n");
    assert.ok(!bruto.includes("NÃO-GRAVAR"));
    assert.ok(!bruto.includes("pedido confidencial"));

    const ferramenta = verificacao.registros.find((r) => r.kind === "tool");
    assert.equal(ferramenta.data.category, "wp_write");
    assert.equal(ferramenta.data.package_markers.length, 1);
    assert.equal(ferramenta.data.package_markers[0].confere, true);
    const prompt = verificacao.registros.find((r) => r.kind === "prompt");
    assert.equal(prompt.data.text_len, "pedido confidencial".length);

    await limpar();
  } finally {
    if (anterior === undefined) delete process.env.CONEXO_AUDIT_DIR;
    else process.env.CONEXO_AUDIT_DIR = anterior;
  }
});
