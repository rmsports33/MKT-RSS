// Provider local do piloto: devolve o texto de um arquivo do repo.
// Uso: vars.arquivo = caminho relativo a esta pasta (tools/promptfoo).
// Se o arquivo for JSON com campo "markdown" (handoff), usa esse campo.
const fs = require("fs");
const path = require("path");

class LocalFileProvider {
  id() {
    return "local-file-provider";
  }

  async callApi(prompt, context) {
    const arquivo =
      (context && context.vars && context.vars.arquivo) || String(prompt || "").trim();
    const full = path.resolve(__dirname, arquivo);
    const raw = fs.readFileSync(full, "utf8");
    let text = raw;
    try {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed.markdown === "string") {
        text = parsed.markdown;
      }
    } catch {
      // arquivo nao-JSON: usa o texto puro
    }
    return { output: text };
  }
}

module.exports = LocalFileProvider;
