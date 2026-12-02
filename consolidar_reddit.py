#!/usr/bin/env python3
"""Consolida JSONs anonimizados de threads Reddit em CSV + árvores JSON.

Aceita:
    - JSON em lote salvo por baixar_reddit_em_lote.js;
    - JSON individual bruto obtido no Reddit (post + comentários);
    - JSON hierárquico exportado pelo coletar_threads_reddit_sem_api.py.

Exemplos:
    python3 consolidar_reddit.py reddit_lote_anonimo_2026-10-26.json thread_1ixu14x.json
    python3 consolidar_reddit.py thread_*.json
    python3 consolidar_reddit.py reddit_lote_anonimo*.json --saida resultados

Não precisa instalar bibliotecas. Arquivos exportados não contêm os nomes de
usuários; apenas se uma mensagem veio do OP (true/false/vazio = desconhecido).
IDs de mensagem são mantidos para conservar a hierarquia da conversa.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from pathlib import Path

COLUNAS = ["thread_id", "mensagem_id", "responde_a", "nivel", "tipo", "op", "titulo", "texto"]
REMOVIDOS = {"[deleted]", "[removed]"}


def texto_limpo(valor):
    if valor is None:
        return None
    texto = html.unescape(str(valor))
    return None if texto.strip().lower() in REMOVIDOS else texto


def is_op(comentario, autor_post):
    # O arquivo do navegador já está anonimizado e traz a classificação.
    if "is_submitter" in comentario:
        v = comentario["is_submitter"]
        if isinstance(v, bool) or v is None:
            return v
    autor = comentario.get("author")
    if not isinstance(autor, str) or autor.lower() in REMOVIDOS:
        return None
    if not isinstance(autor_post, str) or autor_post.lower() in REMOVIDOS:
        return None
    return autor.casefold() == autor_post.casefold()


def csv_da_arvore(resultado):
    thread = resultado["thread_id"]
    raiz = resultado["post"]
    linhas = [{
        "thread_id": thread,
        "mensagem_id": raiz["id"], "responde_a": "", "nivel": 0,
        "tipo": "post", "op": "true", "titulo": raiz.get("titulo") or "",
        "texto": raiz.get("texto") or "",
    }]
    pilha = [(no, 1) for no in reversed(raiz.get("comentarios") or [])]
    visitados = set()
    while pilha:
        no, nivel = pilha.pop()
        nid = no.get("id")
        if not nid or nid in visitados:
            continue
        visitados.add(nid)
        op = no.get("op")
        linhas.append({
            "thread_id": thread, "mensagem_id": nid,
            "responde_a": no.get("responde_a") or "",
            "nivel": "" if no.get("pai_ausente") else nivel,
            "tipo": no.get("tipo") or ("comentario" if nivel == 1 else "resposta"),
            "op": "" if op is None else str(op).lower(), "titulo": "",
            "texto": no.get("texto") or "",
        })
        pilha.extend((child, nivel + 1) for child in reversed(no.get("respostas") or []))
    return linhas


def converter_reddit(dados, fonte):
    if not isinstance(dados, list) or len(dados) < 2:
        raise ValueError("Não é um JSON de post + comentários do Reddit.")
    try:
        post = dados[0]["data"]["children"][0]["data"]
        comentarios = dados[1]["data"]["children"]
        thread = "t3_" + str(post["id"]).removeprefix("t3_")
    except (IndexError, TypeError, KeyError) as e:
        raise ValueError("Estrutura de thread não reconhecida.") from e
    if not isinstance(comentarios, list):
        raise ValueError("Lista de comentários inválida.")
    autor_post = post.get("author")
    nodes = {}
    ordem = []
    mais = 0
    ids_ocultos = 0

    def ler(comentarios):
        nonlocal mais, ids_ocultos
        for item in comentarios:
            if not isinstance(item, dict):
                continue
            kind, d = item.get("kind"), item.get("data") or {}
            if kind == "more":
                mais += 1
                ids_ocultos += d.get("children_count", len(d.get("children") or []))
                continue
            if kind != "t1" or not d.get("id"):
                continue
            ident = "t1_" + str(d["id"]).removeprefix("t1_")
            if ident in nodes:
                continue
            pai = str(d.get("parent_id") or thread)
            if not pai.startswith(("t1_", "t3_")):
                pai = "t1_" + pai
            no = {
                "id": ident, "responde_a": pai,
                "tipo": "comentario" if pai == thread else "resposta",
                "op": is_op(d, autor_post), "texto": texto_limpo(d.get("body")), "respostas": [],
            }
            nodes[ident] = no
            ordem.append(no)
            replies = d.get("replies")
            if isinstance(replies, dict):
                filhos = (replies.get("data") or {}).get("children") or []
                if isinstance(filhos, list):
                    ler(filhos)

    ler(comentarios)
    raiz = {
        "id": thread, "tipo": "post", "op": True,
        "titulo": texto_limpo(post.get("title")),
        "texto": texto_limpo(post.get("selftext")), "comentarios": [],
    }
    for node in ordem:
        pai = node["responde_a"]
        if pai == thread:
            raiz["comentarios"].append(node)
        elif pai in nodes and pai != node["id"]:
            nodes[pai]["respostas"].append(node)
        else:
            node["pai_ausente"] = True
            raiz["comentarios"].append(node)
    qtd = post.get("num_comments")
    qtd = qtd if isinstance(qtd, int) and not isinstance(qtd, bool) else None
    return {
        "fonte": fonte, "thread_id": thread,
        "total_mensagens_exportadas": 1 + len(nodes),
        "total_comentarios_exportados": len(nodes),
        "total_comentarios_informados_pelo_reddit": qtd,
        "blocos_mais_comentarios_nao_expandidos": mais,
        "quantidade_minima_ids_ocultos_nesses_blocos": ids_ocultos,
        "coleta_possivelmente_incompleta": mais > 0 or (qtd is not None and len(nodes) < qtd),
        "post": raiz,
    }


def converter_processado(dados, fonte):
    if not isinstance(dados, dict) or not isinstance(dados.get("post"), dict):
        raise ValueError("Não é uma thread já processada.")
    post = dados["post"]
    thread = dados.get("thread_id") or post.get("id")
    if not isinstance(thread, str) or not thread.startswith("t3_"):
        raise ValueError("ID da thread inválido.")
    # Não grava campos de identificação de usuários, mesmo em arquivos externos.
    def limpar_no(no):
        return {
            "id": str(no["id"]),
            "responde_a": str(no.get("responde_a") or thread),
            "tipo": no.get("tipo") or "resposta",
            "op": no.get("op") if isinstance(no.get("op"), bool) else None,
            "texto": texto_limpo(no.get("texto")),
            "respostas": [limpar_no(child) for child in no.get("respostas", [])],
            **({"pai_ausente": True} if no.get("pai_ausente") else {}),
        }
    raiz = {
        "id": thread, "tipo": "post", "op": True,
        "titulo": texto_limpo(post.get("titulo")),
        "texto": texto_limpo(post.get("texto")),
        "comentarios": [limpar_no(no) for no in post.get("comentarios", [])],
    }
    res = {
        "fonte": fonte, "thread_id": thread, "post": raiz,
        "total_comentarios_informados_pelo_reddit": dados.get("total_comentarios_informados_pelo_reddit"),
        "blocos_mais_comentarios_nao_expandidos": dados.get("blocos_mais_comentarios_nao_expandidos", 0),
        "quantidade_minima_ids_ocultos_nesses_blocos": dados.get("quantidade_minima_ids_ocultos_nesses_blocos", 0),
    }
    total = len(csv_da_arvore(res)) - 1
    res["total_comentarios_exportados"] = total
    res["total_mensagens_exportadas"] = total + 1
    qtd = res["total_comentarios_informados_pelo_reddit"]
    res["coleta_possivelmente_incompleta"] = bool(
        res["blocos_mais_comentarios_nao_expandidos"]
        or (isinstance(qtd, int) and total < qtd)
    )
    return res


def extrair_entradas(path):
    with path.open(encoding="utf-8-sig") as f:
        dados = json.load(f)
    if isinstance(dados, dict) and dados.get("formato") == "reddit_lote_anonimo_v1":
        falhas = dados.get("falhas") or []
        for falha in falhas:
            print("AVISO: Falha no navegador:", falha, file=sys.stderr)
        for item in dados.get("threads") or []:
            yield converter_reddit(item["dados"], f"{path.name}: {item.get('id', '')}")
    elif isinstance(dados, dict) and "post" in dados:
        yield converter_processado(dados, path.name)
    elif isinstance(dados, list):
        yield converter_reddit(dados, path.name)
    else:
        raise ValueError(f"Formato JSON não reconhecido em {path}.")


def preferir(novo, atual):
    """Escolhe a coleta com mais mensagens; em empate prefere a que não parece parcial."""
    n, a = novo["total_comentarios_exportados"], atual["total_comentarios_exportados"]
    if n != a:
        return n > a
    return bool(atual["coleta_possivelmente_incompleta"]) and not novo["coleta_possivelmente_incompleta"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("jsons", nargs="+", type=Path, help="Arquivos JSON (em lote, brutos ou processados)")
    ap.add_argument("--saida", type=Path, default=Path("resultado_reddit"), help="Pasta para os arquivos finais")
    args = ap.parse_args()
    melhores = {}
    erros = 0
    for caminho in args.jsons:
        try:
            for res in extrair_entradas(caminho):
                tid = res["thread_id"]
                if tid not in melhores or preferir(res, melhores[tid]):
                    melhores[tid] = res
                else:
                    print(f"Ignorando repetição de {tid} ({caminho.name}).")
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
            print(f"ERRO {caminho}: {e}", file=sys.stderr)
            erros += 1
    if not melhores:
        print("Nenhuma thread válida encontrada.", file=sys.stderr)
        return 1
    args.saida.mkdir(parents=True, exist_ok=True)
    csvpath = args.saida / "todas_mensagens.csv"
    resumo = []
    with csvpath.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUNAS)
        writer.writeheader()
        for tid, res in melhores.items():
            linhas = csv_da_arvore(res)
            writer.writerows(linhas)
            destino = args.saida / f"thread_{tid.removeprefix('t3_')}.json"
            destino.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
            resumo.append({
                "thread_id": tid, "titulo": res["post"].get("titulo"),
                "mensagens": len(linhas), "comentarios_respostas": len(linhas) - 1,
                "informados_reddit": res.get("total_comentarios_informados_pelo_reddit"),
                "mais_nao_expandidos": res.get("blocos_mais_comentarios_nao_expandidos"),
                "possivelmente_incompleta": res.get("coleta_possivelmente_incompleta"),
            })
            print(f"OK {tid}: {len(linhas)} mensagens" +
                  (" (POSSIVELMENTE INCOMPLETA)" if res["coleta_possivelmente_incompleta"] else ""))
    (args.saida / "resumo_coleta.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nFINAL: {len(melhores)} threads; {sum(v['mensagens'] for v in resumo)} mensagens.")
    print(f"CSV: {csvpath}")
    if erros:
        print(f"Arquivos com erro: {erros}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
