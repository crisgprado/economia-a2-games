#!/usr/bin/env python3
"""
Atualiza o data.json do Economia A2 Games com dados reais:

- Jogos grátis da Epic Games Store (promoção atual de 100% e próximos)
- Maiores descontos da Steam em R$ (categoria "specials")

Só usa a biblioteca padrão do Python 3. Se uma fonte falhar, a outra é
mantida e o erro é registrado em "erros" no JSON. Se TODAS as fontes
falharem, o script sai com código != 0 SEM sobrescrever um data.json bom.
"""

import html
import json
import os
import re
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


TELEGRAM_URL = "https://t.me/s/economiaA2"
LOJAS = {"melila.me": "Mercado Livre", "meli.la": "Mercado Livre",
         "sshopee.me": "Shopee", "s.shopee.com.br": "Shopee",
         "amzzn.me": "Amazon", "amzn.to": "Amazon", "fxop.cc": None, "meli.achados.me": "Mercado Livre", "achados.me": None, "shopee.achados.me": "Shopee", "amazon.achados.me": "Amazon"}


def _preco(texto):
    m = re.search(r"R\$\s*([0-9.]+,[0-9]{2}|[0-9]+)", texto)
    if not m:
        return None
    return float(m.group(1).replace(".", "").replace(",", "."))


def buscar_ofertas_canal():
    """Lê as ofertas recentes do canal público do Telegram."""
    # Pagina o canal (20 posts por pagina) para juntar mais ofertas
    blocos = []
    antes = None
    for _ in range(5):
        url = TELEGRAM_URL + (f"?before={antes}" if antes else "")
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 Chrome/120 Safari/537.36"})
        pagina = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
        novos = re.split(r'tgme_widget_message_wrap', pagina)[1:]
        if not novos:
            break
        blocos = novos + blocos
        ids = [int(i) for i in re.findall(r'data-post="economiaA2/(\d+)"', pagina)]
        if not ids:
            break
        antes = min(ids)
    ofertas = []
    for bloco in blocos:
        links = re.findall(r'href="(https://[^"]+)"', bloco)
        link = next((l for l in links if any(d in l for d in LOJAS)), None)
        if not link:
            continue
        m_texto = re.search(
            r'tgme_widget_message_text[^>]*>(.*?)</div>', bloco, re.S)
        bruto = m_texto.group(1) if m_texto else bloco
        bruto = re.sub(r"<br\s*/?>", "\n", bruto)
        texto = re.sub(r"<[^>]+>", " ", bruto)
        texto = html.unescape(re.sub(r"[ \t]+", " ", texto))
        if "Este grupo usa" in texto:
            continue
        def _valor(p):
            return float(p.replace(".", "").replace(",", "."))
        precos = [_valor(p) for p in
                  re.findall(r"R\$\s*([0-9.]+,[0-9]{2})", texto)]
        if not precos:
            continue
        m_por = re.search(r"[Pp]or:?\s*R\$\s*([0-9.]+(?:,[0-9]{2})?)", texto)
        m_de = re.search(r"[Dd]e:?\s*R\$\s*([0-9.]+(?:,[0-9]{2})?)", texto)
        preco_atual = _valor(m_por.group(1)) if m_por else min(precos)
        preco_antigo = _valor(m_de.group(1)) if m_de else (
            max(precos) if len(precos) > 1 and max(precos) > preco_atual else None)
        linhas = [l.strip(" .>🚨🔥🛍️📣👷⚡🤩") for l in texto.split("\n")]
        linhas = [l for l in linhas if len(l) > 12 and "R$" not in l
                  and "proafiliados" not in l.lower()
                  and "oferta relâmpago" not in l.lower()
                  and "super descontos" not in l.lower()
                  and "atenção" not in l.lower()
                  and "sujeitas a alterações" not in l.lower()
                  and "http" not in l.lower()
                  and "compre aqui" not in l.lower()]
        titulo = max(linhas, key=len)[:120] if linhas else "Oferta do canal"
        loja = next((v for d, v in LOJAS.items() if d in link and v), None)
        if not loja:
            m_loja = re.search(r"#(Amazon|MercadoLivre|Shopee)", texto)
            loja = {"Amazon": "Amazon", "MercadoLivre": "Mercado Livre",
                    "Shopee": "Shopee"}.get(m_loja.group(1)) if m_loja else "Oferta"
        m_img = re.search(r"background-image:url\('(https://cdn[^']+)'\)", bloco)
        imagem = m_img.group(1) if m_img else ""
        ofertas.append({
            "titulo": titulo or "Oferta do canal",
            "loja": loja,
            "preco_atual": preco_atual,
            "preco_antigo": preco_antigo if preco_antigo and preco_antigo > preco_atual else None,
            "link": link,
            "imagem": imagem,
        })
    # Mais recentes primeiro, sem duplicar link
    vistos, unicas = set(), []
    for oferta in reversed(ofertas):
        if oferta["link"] in vistos:
            continue
        vistos.add(oferta["link"])
        unicas.append(oferta)
    return unicas[:60]


def main():
    erros = []
    gratis_epic = []
    ofertas = []
    ofertas_canal = []
    cupons = []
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

    try:
        ofertas_canal = buscar_ofertas_canal()
        print(f"Telegram: {len(ofertas_canal)} oferta(s) do canal.")
    except Exception as exc:  # noqa: BLE001
        erros.append(f"Telegram: {exc}")
        print(f"ERRO Telegram: {exc}", file=sys.stderr)

    if sucesso == 0:
        print("Todas as fontes falharam; data.json NÃO foi sobrescrito.",
              file=sys.stderr)
        return 1

    # Se uma fonte falhou mas já existia data.json, preserva os dados dela
    if (erros or not ofertas_canal) and os.path.exists(DATA_JSON):
        try:
            with open(DATA_JSON, encoding="utf-8") as fh:
                antigo = json.load(fh)
            if not gratis_epic and antigo.get("gratis_epic"):
                gratis_epic = antigo["gratis_epic"]
                print("Epic falhou: mantidos jogos grátis anteriores.")
            if not ofertas and antigo.get("ofertas"):
                ofertas = antigo["ofertas"]
                print("Steam falhou: mantidas ofertas anteriores.")
            if not ofertas_canal and antigo.get("ofertas_canal"):
                ofertas_canal = antigo["ofertas_canal"]
                print("Telegram falhou: mantidas ofertas do canal anteriores.")
            cupons = antigo.get("cupons") or []
        except (OSError, ValueError):
            pass

    if not cupons and os.path.exists(DATA_JSON):
        try:
            with open(DATA_JSON, encoding="utf-8") as fh:
                cupons = json.load(fh).get("cupons") or []
        except (OSError, ValueError):
            pass

    saida = {
        "atualizado_em": datetime.now(FUSO_BR).isoformat(timespec="seconds"),
        "gratis_epic": gratis_epic,
        "ofertas": ofertas,
        "ofertas_canal": ofertas_canal,
        "cupons": cupons,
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
