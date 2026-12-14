// Plugin OpenCode (formato v2): SearXNG sob demanda com parada por ociosidade.
//
// - Antes de comandos shell de pesquisa (research_candidates, pilotos
//   oficiais, menção a searxng), garante Docker + container no ar;
// - Motor parado por SEARXNG_IDLE_STOP_MINUTES (padrao 15) e sem uso
//   recente (memoria do plugin ou heartbeat output/.searxng_last_use
//   gravado pelo motor), desliga o container para nao gastar memoria.
// Plugin de projeto: carrega na proxima sessao do OpenCode neste repo.
import { execFile, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const BASE = (process.env.CONEXO_SEARXNG_URL || "http://127.0.0.1:8888").replace(/\/$/, "");
const IDLE_MS = Number(process.env.SEARXNG_IDLE_STOP_MINUTES || 15) * 60 * 1000;
const PADRAO_PESQUISA = /research_candidates|descobrir_fontes|piloto_oficial|CONEXO_SEARXNG|searxng/i;

function run(cmd, args, opts = {}) {
  return new Promise((resolve) => {
    execFile(cmd, args, { timeout: opts.timeout || 120000, cwd: opts.cwd },
      (err, stdout, stderr) => resolve({ code: err ? 1 : 0, stdout: stdout || "", stderr: stderr || "" }));
  });
}

async function saudavel() {
  for (const caminho of ["/healthz", "/"]) {
    try {
      const r = await fetch(BASE + caminho, { signal: AbortSignal.timeout(2000) });
      if (r.ok) return true;
    } catch { /* tenta o proximo caminho */ }
  }
  return false;
}

const SearXngAutostart = {
  id: "conexo-searxng-autostart",
  setup: async (ctx) => {
    const directory = ctx.directory || (ctx.location && ctx.location.directory) || process.cwd();
    const compose = path.join(directory, "infra", "searxng", "docker-compose.yml");
    const heartbeat = path.join(directory, "output", ".searxng_last_use");
    let ultimoUso = Date.now();

    async function garantirDocker() {
      let ps = await run("docker", ["ps", "--format", "{{.Names}}"], { timeout: 15000 });
      if (ps.code === 0) return true;
      if (process.platform === "win32") {
        const exe = path.join(process.env.LOCALAPPDATA || "", "Programs", "DockerDesktop", "Docker Desktop.exe");
        if (fs.existsSync(exe)) {
          try { spawn(exe, [], { detached: true, stdio: "ignore" }).unref(); } catch { return false; }
          for (let i = 0; i < 30; i++) {
            await new Promise((r) => setTimeout(r, 5000));
            ps = await run("docker", ["ps", "--format", "{{.Names}}"], { timeout: 15000 });
            if (ps.code === 0) return true;
          }
        }
      }
      return false;
    }

    async function garantir() {
      ultimoUso = Date.now();
      if (await saudavel()) return;
      if (!(await garantirDocker())) return;
      await run("docker", ["compose", "-f", compose, "up", "-d"], { timeout: 180000, cwd: directory });
      for (let i = 0; i < 12; i++) {
        if (await saudavel()) return;
        await new Promise((r) => setTimeout(r, 5000));
      }
    }

    const timer = setInterval(async () => {
      try {
        let ultimo = ultimoUso;
        try { ultimo = Math.max(ultimo, fs.statSync(heartbeat).mtimeMs); } catch { /* sem heartbeat */ }
        if (Date.now() - ultimo < IDLE_MS) return;
        if (!(await saudavel())) return;
        await run("docker", ["compose", "-f", compose, "stop"], { timeout: 60000, cwd: directory });
      } catch { /* nunca derruba a sessao */ }
    }, 60000);
    if (timer.unref) timer.unref();

    const registro = await ctx.tool.hook("execute.before", async (event) => {
      try {
        const args = (event && event.input) || {};
        const comando = String(args.command || (args.args && args.args.command) || "");
        if (!PADRAO_PESQUISA.test(comando)) return;
        await garantir();
      } catch { /* best-effort: o motor segue com RSS se algo falhar */ }
    });

    return async () => {
      clearInterval(timer);
      try { await registro.dispose(); } catch { /* unload best-effort */ }
    };
  },
};

export default SearXngAutostart;
