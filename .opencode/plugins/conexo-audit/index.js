// Plugin OpenCode (formato v2): auditoria de proveniência do que os agentes
// fazem nas sessões deste projeto.
//
// - Registra chamadas de ferramentas (hash da entrada, categoria, chaves,
//   marcadores cxeg-package encontrados) e admissões de prompt (hash/tamanho,
//   nunca o texto).
// - Grava JSONL encadeado por hash em output/audit/<sessao>-<AAAAMMDD>.jsonl.
// - É best-effort: qualquer falha é ignorada e nunca derruba a sessão.
//
// Configuração por ambiente (tudo opcional):
//   CONEXO_AUDIT_DISABLED=1     desliga o plugin
//   CONEXO_AUDIT_DIR=<dir>     diretório de saída (padrão output/audit)
//   CONEXO_AUDIT_EVENTS=<re>   assina o fluxo de eventos só para tipos que
//                              casem com a regex (desligado por padrão)
//
// Este plugin NÃO aprova, NÃO publica e NÃO substitui o manifesto de versão.
import path from "node:path";
import {
  appendRecord,
  readChainState,
  resumirPrompt,
  sanitizarIdSessao,
  summarizeToolInput,
} from "./audit_core.mjs";

const DESLIGADO = process.env.CONEXO_AUDIT_DISABLED === "1";

const ConexoAudit = {
  id: "conexo-audit",
  setup: async (ctx) => {
    if (DESLIGADO) return;

    const diretorio = (ctx && ctx.directory)
      || (ctx && ctx.location && ctx.location.directory)
      || process.cwd();
    const auditDir = path.resolve(diretorio, process.env.CONEXO_AUDIT_DIR || path.join("output", "audit"));
    const estados = new Map(); // arquivo -> { chain, seq }
    const registros = [];
    let controlador = null;

    function registrar(sessaoId, tipo, dados) {
      try {
        const dia = new Date().toISOString().slice(0, 10).replaceAll("-", "");
        const sessao = sanitizarIdSessao(sessaoId);
        let arquivo = path.join(auditDir, `${sessao}-${dia}.jsonl`);
        let estado = estados.get(arquivo);
        if (!estado) {
          const lido = readChainState(arquivo);
          if (lido.status === "corrompido") {
            arquivo = path.join(auditDir, `${sessao}-${dia}-${Date.now()}.jsonl`);
            estado = { chain: "GENESIS", seq: 0 };
          } else {
            estado = { chain: lido.chain, seq: lido.seq };
          }
          estados.set(arquivo, estado);
        }
        const novo = appendRecord(arquivo, {
          ts: new Date().toISOString(),
          session_id: sessao,
          kind: tipo,
          data: dados,
        }, estado);
        estados.set(arquivo, novo);
      } catch {
        // auditoria nunca derruba a sessão
      }
    }

    try {
      if (ctx && ctx.tool && typeof ctx.tool.hook === "function") {
        registros.push(await ctx.tool.hook("execute.before", (evento) => {
          try {
            const ferramenta = String(
              (evento && (evento.tool || evento.name || evento.toolName || evento.id)) || "unknown",
            );
            const entrada = (evento && evento.input) || {};
            const sessao = evento && (evento.sessionID || evento.session_id
              || (evento.session && evento.session.id));
            registrar(sessao, "tool", summarizeToolInput(ferramenta, entrada));
          } catch {
            // ignora registro individual
          }
        }));
      }
    } catch {
      // hook indisponível nesta versão
    }

    try {
      if (ctx && ctx.session && typeof ctx.session.hook === "function") {
        registros.push(await ctx.session.hook("prompt", (evento) => {
          try {
            const sessao = evento && (evento.sessionID || evento.session_id
              || (evento.session && evento.session.id));
            registrar(sessao, "prompt", resumirPrompt(evento));
          } catch {
            // ignora registro individual
          }
        }));
      }
    } catch {
      // hook indisponível nesta versão
    }

    try {
      const filtro = process.env.CONEXO_AUDIT_EVENTS;
      if (filtro && ctx && ctx.event && typeof ctx.event.subscribe === "function") {
        const regex = new RegExp(filtro);
        controlador = new AbortController();
        const sinal = controlador.signal;
        void (async () => {
          try {
            for await (const evento of ctx.event.subscribe({ signal: sinal })) {
              try {
                const tipo = String((evento && evento.type) || "?");
                if (!regex.test(tipo)) continue;
                const props = (evento && evento.properties) || {};
                registrar(evento && (evento.sessionID || props.sessionID), "event", { event_type: tipo });
              } catch {
                // ignora evento individual
              }
            }
          } catch {
            // stream encerrado
          }
        })();
      }
    } catch {
      // assinatura de eventos indisponível
    }

    return async () => {
      try {
        if (controlador) controlador.abort();
      } catch {
        // best-effort
      }
      for (const registro of registros) {
        try {
          await registro.dispose();
        } catch {
          // best-effort
        }
      }
    };
  },
};

export default ConexoAudit;
