# 🎮 Economia A2 Games

Página de ofertas de games em português, com **jogos grátis da Epic Games** e os **maiores descontos da Steam em reais**, atualizada automaticamente a cada 6 horas.

> Vem economizar com a gente!

📣 Acompanhe também nos canais do Economia A2:
[Telegram](https://t.me/economiaA2) · [WhatsApp](https://whatsapp.com/channel/0029Vb7IcRlI1rcbV3vScT2n)

## Como funciona

- `index.html` — página única (HTML + CSS + JS puro, sem frameworks). Ao abrir, ela busca o `data.json` e monta as seções "Grátis agora" (com contagem regressiva) e "Maiores descontos" (com filtros por loja e faixa de preço).
- `data.json` — os dados exibidos na página: jogos grátis, ofertas e a data/hora da última atualização.
- `scripts/atualizar.py` — script em Python 3 (só biblioteca padrão) que busca os dados nas lojas e regenera o `data.json`.
- `.github/workflows/atualizar.yml` — GitHub Actions que roda o script **a cada 6 horas** (e manualmente, quando quiser) e faz commit do `data.json` se algo mudou. Como o GitHub Pages republica a cada commit, o site fica sempre atualizado sozinho.

Se uma das fontes falhar, a outra continua valendo e o erro fica registrado no campo `erros` do `data.json`. Se todas falharem, o script não sobrescreve o último `data.json` bom.

## Fontes de dados

| Loja | O que buscamos | Fonte |
| --- | --- | --- |
| Epic Games | Jogos grátis da semana (promoção de 100%) e próximos grátis | `store-site-backend-static.ak.epicgames.com/freeGamesPromotions` (pt-BR / BR) |
| Steam | Promoções em destaque com preço em R$ | `store.steampowered.com/api/featuredcategories` (`cc=br`, categoria `specials`) |

Os preços e a disponibilidade podem mudar a qualquer momento nas lojas — confira sempre o valor final antes de comprar.

## Como publicar no GitHub Pages

1. Crie um repositório **público** no GitHub (ex.: `economia-a2-games`) e envie estes arquivos para a branch `main`.
2. No repositório, vá em **Settings → Pages**.
3. Em **Build and deployment → Source**, escolha **Deploy from a branch**.
4. Selecione a branch `main` e a pasta `/ (root)` e clique em **Save**.
5. Em alguns minutos o site estará no ar em `https://SEU-USUARIO.github.io/economia-a2-games/`.
6. Em **Settings → Actions → General → Workflow permissions**, confirme que está marcado **Read and write permissions** (necessário para o robô commitar o `data.json`).

Pronto: a partir daí o GitHub Actions atualiza as ofertas sozinho a cada 6 horas. Para forçar uma atualização, vá em **Actions → Atualizar ofertas → Run workflow**.

## Rodar localmente

```bash
python3 scripts/atualizar.py        # gera/atualiza o data.json com dados reais
python3 -m http.server 8000         # serve a página em http://localhost:8000
```

## Estrutura de arquivos

```
economia-a2-games/
├── index.html                      # a página
├── data.json                       # dados gerados automaticamente
├── assets/
│   └── logo.webp                   # logo Economia A2 Games
├── scripts/
│   └── atualizar.py                # busca Epic + Steam e gera o data.json
└── .github/
    └── workflows/
        └── atualizar.yml           # atualização automática a cada 6h
```

## Próximos passos

- [ ] **Xbox / Microsoft Store**: adicionar ofertas e jogos do Game Pass (integração mais trabalhosa, fica para a fase 2).
- [ ] **Links de afiliado**: Nuuvem, Fanatical e Humble para monetizar as indicações.
- [ ] **Menor preço histórico** de cada jogo, para mostrar quando é o melhor momento de comprar.
- [ ] **Calendário de promoções** (Steam Sale, Black Friday etc.).
- [ ] **Alerta nos canais**: avisar no Telegram/WhatsApp quando sair um jogo grátis novo.
- [ ] Domínio próprio (ex.: `games.economiaa2.com.br`) apontando para o GitHub Pages.

---

Um projeto **Economia A2**. Vem economizar com a gente! 💙💛
