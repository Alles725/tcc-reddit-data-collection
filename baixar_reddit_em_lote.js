/*
  Coleta Reddit em lote a partir do navegador já autenticado.
  Rode somente no Console de uma aba https://www.reddit.com/.
  Não usa credenciais de desenvolvedor. Não envia dados a terceiros.
  O arquivo gerado NÃO contém usernames nem IDs de perfis;
  preserva apenas IDs de mensagens e a informação OP / não OP / desconhecido.
  Se uma requisição falhar, registra a falha e segue. Se receber HTTP 429,
  interrompe o lote para respeitar a limitação de requisições.
*/
(() => {
  "use strict";
  if (!["www.reddit.com", "reddit.com"].includes(location.hostname)) {
    alert("Abra https://www.reddit.com/ numa aba, entre na sua conta e execute este script nessa aba.");
    return;
  }
  const anterior = document.getElementById("coletor-reddit-tcc-ui");
  if (anterior) anterior.remove();
  const tela = document.createElement("div");
  tela.id = "coletor-reddit-tcc-ui";
  Object.assign(tela.style, {
    position: "fixed", zIndex: "2147483647", inset: "0", background: "rgba(0,0,0,.75)",
    display: "flex", alignItems: "center", justifyContent: "center", padding: "20px",
    fontFamily: "Arial, sans-serif", color: "#141414"
  });
  tela.innerHTML = `
    <div style="background:white;border-radius:14px;padding:22px;width:min(680px,94vw);max-height:90vh;overflow:auto;box-shadow:0 8px 50px #0006">
      <h2 style="margin:0 0 12px;font-size:23px">Coletar threads para o TCC</h2>
      <p style="line-height:1.5;margin:0 0 12px">Cole os links do Reddit abaixo (um por linha). O navegador tentará ler cada thread usando sua sessão atual e salvará <b>um único JSON anonimizado</b>.</p>
      <textarea id="tcc-links" placeholder="https://www.reddit.com/r/brdev/comments/1ixu14x/..." style="height:165px;width:100%;box-sizing:border-box;padding:10px;border:1px solid #aaa;border-radius:7px;font:13px monospace;resize:vertical"></textarea>
      <div style="display:flex;gap:10px;align-items:center;margin-top:12px;flex-wrap:wrap">
        <button id="tcc-iniciar" style="padding:10px 18px;color:white;background:#d84922;border:0;border-radius:8px;font-weight:700;cursor:pointer">Iniciar coleta</button>
        <button id="tcc-fechar" style="padding:10px 18px;background:#eee;border:0;border-radius:8px;cursor:pointer">Fechar</button>
        <span id="tcc-contagem" style="font-size:13px"></span>
      </div>
      <pre id="tcc-status" style="white-space:pre-wrap;word-break:break-word;margin:14px 0 0;background:#f2f2f2;padding:12px;border-radius:8px;max-height:220px;overflow:auto;font:12px/1.5 monospace">Pronto para iniciar.</pre>
      <p style="margin:10px 0 0;font-size:12px;color:#555">Não feche esta aba durante a coleta. Se o Reddit bloquear alguma thread, ela será marcada como falha. Este script não tenta contornar bloqueios.</p>
    </div>`;
  document.body.appendChild(tela);
  const byId = (id) => tela.querySelector(`#${id}`);
  const status = byId("tcc-status");
  const contador = byId("tcc-contagem");
  const botao = byId("tcc-iniciar");
  byId("tcc-fechar").onclick = () => { if (!botao.disabled) tela.remove(); };
  const log = (msg) => { status.textContent += "\n" + msg; status.scrollTop = status.scrollHeight; };
  const espera = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const extrairId = (linha) => {
    const url = linha.match(/(?:https?:\/\/)?(?:www\.|old\.|sh\.)?reddit\.com\/(?:r\/[^/\s)]+\/)?comments\/([a-z0-9]+)/i);
    if (url) return url[1].toLowerCase();
    const curto = linha.match(/(?:https?:\/\/)?(?:www\.)?redd\.it\/([a-z0-9]+)/i);
    return curto ? curto[1].toLowerCase() : null;
  };
  const limpaTexto = (txt) => (typeof txt === "string" ? txt : null);
  function limpaComentarios(filhos, autorOP) {
    return (Array.isArray(filhos) ? filhos : []).flatMap((item) => {
      if (!item || !item.data) return [];
      const d = item.data;
      if (item.kind === "more") {
        return [{ kind: "more", data: { children_count: Array.isArray(d.children) ? d.children.length : 0 } }];
      }
      if (item.kind !== "t1" || !d.id) return [];
      const author = typeof d.author === "string" ? d.author : null;
      const autorConhecido = author !== null && author !== "[deleted]" && author !== "[removed]";
      let op = null;
      if (autorConhecido) {
        if (typeof d.is_submitter === "boolean") op = d.is_submitter;
        else if (autorOP) op = author.toLowerCase() === autorOP.toLowerCase();
      }
      const replies = d.replies && typeof d.replies === "object"
        ? limpaComentarios(d.replies.data?.children, autorOP) : [];
      return [{kind: "t1", data: {
        id: String(d.id), parent_id: String(d.parent_id || ""),
        body: limpaTexto(d.body), is_submitter: op,
        replies: {kind: "Listing", data: {children: replies}}
      }}];
    });
  }
  function anonimizar(json, id) {
    if (!Array.isArray(json) || json.length < 2) throw new Error("Resposta não é o JSON de uma thread.");
    const p = json[0]?.data?.children?.[0]?.data;
    const comments = json[1]?.data?.children;
    if (!p || !p.id || !Array.isArray(comments)) throw new Error("Estrutura da thread não reconhecida.");
    const op = typeof p.author === "string" && p.author !== "[deleted]" ? p.author : null;
    return {
      id,
      dados: [
        {kind: "Listing", data: {children: [{kind: "t3", data: {
          id: String(p.id), title: limpaTexto(p.title), selftext: limpaTexto(p.selftext),
          num_comments: Number.isInteger(p.num_comments) ? p.num_comments : null
        }}]}},
        {kind: "Listing", data: {children: limpaComentarios(comments, op)}}
      ]
    };
  }
  function salvar(obj) {
    const blob = new Blob([JSON.stringify(obj, null, 2)], {type: "application/json;charset=utf-8"});
    const uri = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = uri;
    a.download = `reddit_lote_anonimo_${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(uri), 15000);
  }
  botao.onclick = async () => {
    const entradas = byId("tcc-links").value.split(/[\r\n]+/).map(s => s.trim()).filter(Boolean);
    const vistos = new Set();
    const ids = [];
    const invalidos = [];
    for (const linha of entradas) {
      const id = extrairId(linha);
      if (!id) { invalidos.push(linha.slice(0, 140)); continue; }
      if (!vistos.has(id)) {vistos.add(id); ids.push(id);}
    }
    if (!ids.length) {status.textContent = "Nenhum link válido foi encontrado."; return;}
    botao.disabled = true;
    byId("tcc-fechar").disabled = true;
    status.textContent = `Links únicos: ${ids.length}. Linhas não reconhecidas: ${invalidos.length}.`;
    const resultado = {formato: "reddit_lote_anonimo_v1", coletado_em: new Date().toISOString(),
      threads: [], falhas: invalidos.map(entrada => ({entrada, erro: "Link inválido"}))};
    for (let i = 0; i < ids.length; i++) {
      const id = ids[i];
      contador.textContent = `${i + 1} / ${ids.length}`;
      const url = `/comments/${id}.json?limit=500&depth=100&raw_json=1`;
      try {
        const resp = await fetch(url, {credentials: "same-origin", headers: {Accept: "application/json"}});
        if (!resp.ok) {
          const erro = `HTTP ${resp.status}`;
          resultado.falhas.push({id, erro}); log(`FALHA ${id}: ${erro}`);
          if (resp.status === 429) {
            for (const pendente of ids.slice(i + 1)) resultado.falhas.push({id: pendente, erro: "Não tentado: limite 429"});
            log("Limite de requisições (429). Interrompendo a coleta.");
            break;
          }
        } else {
          const json = await resp.json();
          const anon = anonimizar(json, id);
          resultado.threads.push(anon);
          log(`OK ${id}`);
        }
      } catch (e) {
        resultado.falhas.push({id, erro: String(e.message || e)});
        log(`FALHA ${id}: ${String(e.message || e)}`);
      }
      if (i < ids.length - 1) await espera(1700);
    }
    try {
      salvar(resultado);
      log(`FIM: ${resultado.threads.length} threads baixadas; ${resultado.falhas.length} falhas. Arquivo JSON salvo.`);
    } catch(e) {log(`Erro ao baixar arquivo: ${String(e)}`);}
    botao.disabled = false;
    byId("tcc-fechar").disabled = false;
    botao.textContent = "Reiniciar coleta";
  };
})();
