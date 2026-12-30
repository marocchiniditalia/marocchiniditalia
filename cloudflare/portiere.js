// Portiere delle foto (Cloudflare Worker, piano gratuito).
// Ogni minuto guarda se la redazione ha mandato una foto al bot Telegram e, se sì,
// fa partire subito il lavoro "Foto della redazione" su GitHub (foto online in 3-4 minuti).
// Non legge né salva le foto: le prende GitHub. Variabili segrete da impostare su Cloudflare:
//   TELEGRAM_BOT_TOKEN, TELEGRAM_ADMIN_CHAT, GITHUB_TOKEN (chiave fine-grained: solo questo repo, Actions read/write)
const REPO = "marocchiniditalia/marocchiniditalia";
const WORKFLOW = "foto-redazione.yml";

async function controlla(env) {
  const tg = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/getUpdates?timeout=0`);
  const d = await tg.json();
  if (!d.ok) return `telegram: ${d.description}`;
  const foto = d.result.some((u) => {
    const m = u.message || {};
    const img = m.photo || (m.document && (m.document.mime_type || "").startsWith("image/"));
    return img && String((m.chat || {}).id) === String(env.TELEGRAM_ADMIN_CHAT);
  });
  if (!foto) return "nessuna foto";
  const gh = {
    Authorization: `Bearer ${env.GITHUB_TOKEN}`,
    Accept: "application/vnd.github+json",
    "User-Agent": "marocchiniditalia-portiere",
    "X-GitHub-Api-Version": "2022-11-28",
  };
  for (const status of ["queued", "in_progress"]) {  // già partito: non serve rifarlo
    const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/runs?status=${status}&per_page=1`, { headers: gh });
    if (r.ok && (await r.json()).total_count > 0) return "già in corso";
  }
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
    method: "POST", headers: gh, body: JSON.stringify({ ref: "main" }),
  });
  return r.status === 204 ? "foto trovata: lavoro avviato" : `github: ${r.status}`;
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(controlla(env));
  },
  async fetch(request, env) {  // aprendo l'indirizzo del Worker si fa una prova e si vede il risultato
    return new Response(`Portiere attivo: ${await controlla(env)}`);
  },
};
