#!/usr/bin/env python3
"""
Atualiza o data.json do Economia A2 Games com dados reais:

- Jogos grátis da Epic Games Store (promoção atual de 100% e próximos)
- Maiores descontos da Steam em R$ (categoria "specials")

Só usa a biblioteca padrão do Python 3. Se uma fonte falhar, a outra é
mantida e o erro é registrado em "erros" no JSON. Se TODAS as fontes
falharem, o script sai com código != 0 SEM sobrescrever um data.json bom.
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

FUSO_BR = timezone(timedelta(hours=-3))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_JSON = os.path.join(RAIZ, "data.json")

EPIC_URL = (
    "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
    "?locale=pt-BR&country=BR&allowCountries=BR"
)
STEAM_URL = (
    "https://store.steampowered.com/api/featuredcategories"
    "?cc=br&l=portuguese"
)

HEADERS = {
    "User-Agent": "EconomiaA2Games/1.0 (+https://github.com/crisgprado/economia-a2-games)",
    "Accept": "application/json",
}


def buscar_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def imagem_epic(elemento):
    """Escolhe a melhor imagem (capa larga) de um elemento da Epic."""
    imagens = elemento.get("keyImages") or []
    preferencia = ["OfferImageWide", "DieselStoreFrontWide", "Thumbnail",
                   "OfferImageTall", "DieselStoreFrontTall"]
    for tipo in preferencia:
        for img in imagens:
            if img.get("type") == tipo and img.get("url"):
                return img["url"]
    return imagens[0]["url"] if imagens and imagens[0].get("url") else ""


def slug_epic(elemento):
    candidatos = []
    mappings = (elemento.get("catalogNs") or {}).get("mappings") or []
    candidatos += [m.get("pageSlug") for m in mappings]
    candidatos.append(elemento.get("productSlug"))
    offer_mappings = elemento.get("offerMappings") or []
    candidatos += [m.get("pageSlug") for m in offer_mappings]
    for c in candidatos:
        if isinstance(c, str) and c.strip() and c.strip() != "[]":
            return c.strip()
    return ""


def link_epic(elemento):
    slug = slug_epic(elemento)
    if slug:
        return "https://store.epicgames.com/pt-BR/p/" + slug
    return "https://store.epicgames.com/pt-BR/free-games"


def buscar_gratis_epic():
    """Retorna lista de jogos grátis agora (e próximos) da Epic."""
    dados = buscar_json(EPIC_URL)
    elementos = (
        dados.get("data", {})
        .get("Catalog", {})
        .get("searchStore", {})
        .get("elements", [])
    )
    agora = datetime.now(timezone.utc)
    gratis = []

    for el in elementos:
        promocoes = el.get("promotions") or {}
        preco_total = ((el.get("price") or {}).get("totalPrice") or {})
        preco_antigo = (preco_total.get("originalPrice") or 0) / 100.0 or None

        # Promoção atual de 100% => grátis agora
        for grupo in promocoes.get("promotionalOffers") or []:
            for oferta in grupo.get("promotionalOffers") or []:
                desconto = (oferta.get("discountSetting") or {}).get(
                    "discountPercentage"
                )
                if desconto != 0:
                    continue
                fim = oferta.get("endDate")
                # discountPercentage == 0 na Epic significa 100% de desconto
                gratis.append({
                    "titulo": el.get("title", "Jogo grátis"),
                    "loja": "Epic Games",
                    "status": "gratis_agora",
                    "preco_atual": 0.0,
                    "preco_antigo": round(preco_antigo, 2) if preco_antigo else None,
                    "desconto_pct": 100,
                    "imagem": imagem_epic(el),
                    "link": link_epic(el),
                    "fim": fim,
                })

        # Próxima promoção de 100% => grátis em breve
        for grupo in promocoes.get("upcomingPromotionalOffers") or []:
            for oferta in grupo.get("promotionalOffers") or []:
                desconto = (oferta.get("discountSetting") or {}).get(
                    "discountPercentage"
                )
                if desconto != 0:
                    continue
                inicio = oferta.get("startDate")
                try:
                    inicio_dt = datetime.fromisoformat(
                        inicio.replace("Z", "+00:00")) if inicio else None
                except ValueError:
                    inicio_dt = None
                if inicio_dt and inicio_dt <= agora:
                    continue  # já começou; entra como grátis agora
                gratis.append({
                    "titulo": el.get("title", "Jogo grátis"),
                    "loja": "Epic Games",
                    "status": "em_breve",
                    "preco_atual": 0.0,
                    "preco_antigo": round(preco_antigo, 2) if preco_antigo else None,
                    "desconto_pct": 100,
                    "imagem": imagem_epic(el),
                    "link": link_epic(el),
                    "inicio": inicio,
                    "fim": oferta.get("endDate"),
                })

    # Remove duplicados (mesmo título+status), grátis agora primeiro
    vistos = set()
    unicos = []
    for jogo in sorted(gratis, key=lambda j: 0 if j["status"] == "gratis_agora" else 1):
        chave = (jogo["titulo"], jogo["status"])
        if chave in vistos:
            continue
        vistos.add(chave)
        unicos.append(jogo)
    return unicos


def buscar_ofertas_steam():
    """Retorna as ofertas em destaque (specials) da Steam em R$."""
    dados = buscar_json(STEAM_URL)
    itens = (dados.get("specials") or {}).get("items") or []
    ofertas = []

    for item in itens:
        preco_atual = (item.get("final_price") or 0) / 100.0
        preco_antigo = (item.get("original_price") or 0) / 100.0
        desconto = item.get("discount_percent") or 0
        if preco_antigo <= 0 or desconto <= 0:
            continue
        app_id = item.get("id")
        imagem = item.get("large_capsule_image") or item.get("header_image") or ""
        if not imagem and app_id:
            imagem = (
                "https://shared.akamai.steamstatic.com/store_item_assets/"
                f"steam/apps/{app_id}/header.jpg"
            )
        ofertas.append({
            "titulo": item.get("name", "Jogo em oferta"),
            "loja": "Steam",
            "preco_atual": round(preco_atual, 2),
            "preco_antigo": round(preco_antigo, 2) if preco_antigo else None,
            "desconto_pct": int(desconto),
            "imagem": imagem,
            "link": f"https://store.steampowered.com/app/{app_id}" if app_id else "https://store.steampowered.com/",
        })

    # Maiores descontos primeiro
    ofertas.sort(key=lambda o: o["desconto_pct"], reverse=True)
    return ofertas


def main():
    erros = []
    gratis_epic = []
    ofertas = []
    sucesso = 0

    try:
        gratis_epic = buscar_gratis_epic()
        sucesso += 1
        print(f"Epic: {len(gratis_epic)} jogo(s) grátis encontrado(s).")
    except Exception as exc:  # noqa: BLE001 - registrar e seguir
        erros.append(f"Epic Games: {exc}")
        print(f"ERRO Epic: {exc}", file=sys.stderr)

    try:
        ofertas = buscar_ofertas_steam()
        sucesso += 1
        print(f"Steam: {len(ofertas)} oferta(s) encontrada(s).")
    except Exception as exc:  # noqa: BLE001
        erros.append(f"Steam: {exc}")
        print(f"ERRO Steam: {exc}", file=sys.stderr)

    if sucesso == 0:
        print("Todas as fontes falharam; data.json NÃO foi sobrescrito.",
              file=sys.stderr)
        return 1

    # Se uma fonte falhou mas já existia data.json, preserva os dados dela
    if erros and os.path.exists(DATA_JSON):
        try:
            with open(DATA_JSON, encoding="utf-8") as fh:
                antigo = json.load(fh)
            if not gratis_epic and antigo.get("gratis_epic"):
                gratis_epic = antigo["gratis_epic"]
                print("Epic falhou: mantidos jogos grátis anteriores.")
            if not ofertas and antigo.get("ofertas"):
                ofertas = antigo["ofertas"]
                print("Steam falhou: mantidas ofertas anteriores.")
        except (OSError, ValueError):
            pass

    saida = {
        "atualizado_em": datetime.now(FUSO_BR).isoformat(timespec="seconds"),
        "gratis_epic": gratis_epic,
        "ofertas": ofertas,
        "erros": erros,
    }

    temporario = DATA_JSON + ".tmp"
    with open(temporario, "w", encoding="utf-8") as fh:
        json.dump(saida, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(temporario, DATA_JSON)
    print(f"data.json atualizado em {saida['atualizado_em']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
