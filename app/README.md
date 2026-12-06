# Notas (app)

App de celular para dar nota nas músicas e ver os álbuns da planilha
`music_db_ratings`. É um site que se instala na tela inicial (PWA) e abre em
tela cheia, como um app.

- **Início**: quanto da planilha já tem nota, os álbuns pela metade
  ("Continuar avaliando") e os últimos álbuns com todas as músicas avaliadas.
- **Álbuns**: busca por álbum, artista, gênero, ano ou década; filtros
  (todos / faltando / completos) e ordenação.
- **Álbum**: nota do álbum, barra de quanto falta e as músicas. Tocar numa
  música abre as notas; escolher uma salva na planilha e já pula para a
  próxima sem nota.
- **Números**: distribuição das notas, curiosidades, top artistas, melhores
  álbuns, gêneros, décadas e anos.

## Como ele usa a planilha

- Lê as abas `Music` e `Albums` inteiras e grava só a coluna `Rating` da
  `Music`, na linha da música. A linha é conferida por `ArtistID` + `AlbumID`
  + `TrackName` antes de gravar; se as linhas mudaram de lugar, ele acha a
  música de novo.
- As notas dos álbuns (`RawScore`, `FinalScore`) continuam sendo as fórmulas
  da planilha. Depois de avaliar, o app relê a aba `Albums` para mostrar o
  valor recalculado.
- Não mexe em cabeçalhos nem em outras colunas, então a ingestão diária
  (`run.py`, `enrich_albums.py`) segue igual, e o AppSheet continua
  funcionando ao lado.
- A escala vem da planilha: 1 a 10, de 0,5 em 0,5 se já houver notas
  quebradas. Para forçar outra, defina `RATING_MIN`, `RATING_MAX` e
  `RATING_STEP` na Vercel.
- Guarda uma cópia da planilha no celular: abre na hora e mostra a última
  cópia se estiver sem internet.

O app não tem login: quem tiver o link consegue ver e mudar as notas. Ele
pede aos buscadores para não indexar.

## Publicar na Vercel (uma vez, dá para fazer pelo celular)

Quem publica é a Action `Deploy app` (`.github/workflows/deploy-app.yml`),
com o mesmo `GCP_SA_JSON` que o update da planilha usa. Ela só precisa de um
token da Vercel:

1. Entre em https://vercel.com com a conta do GitHub e escolha o plano
   **Hobby** (grátis, sem cartão).
2. Na Vercel: **Account Settings → Tokens → Create**. Copie o token.
3. No GitHub (pelo site; no celular, se o menu não aparecer, peça a versão
   para computador): **Settings → Secrets and variables → Actions → New
   repository secret**, nome `VERCEL_TOKEN`, valor o token.
4. Rode a Action: **Actions → Deploy app → Run workflow**. Ela cria o projeto
   `notas` na Vercel, publica e confere que o app consegue ler a planilha.

Depois disso, cada mudança em `app/` na `main` publica sozinha. O endereço
do app fica no painel da Vercel (projeto `notas` → **Domains** ou **Visit**):
o repositório é público e o app não tem login, então a Action não imprime o
endereço nos logs.

Opcionais (variáveis do projeto na Vercel): `SPREADSHEET_ID` (pula a busca
da planilha pelo nome) e `SPREADSHEET_NAME` (se a planilha mudar de nome).

## Instalar no celular

- **iPhone**: abra o link no Safari → Compartilhar → **Adicionar à Tela de
  Início**.
- **Android**: abra no Chrome → menu ⋮ → **Instalar app** (ou "Adicionar à
  tela inicial").

## Rodar no computador

```sh
cd app
npm install
npm run mock        # dados inventados, sem planilha: http://localhost:3000
GCP_SA_JSON="$(cat ../lastfm-to-sheets-ed442fe7881c.json)" npm run dev   # planilha de verdade
npm test            # código da planilha contra uma API do Google simulada
```

`npm run icons` gera os PNGs do ícone a partir de `public/icon.svg`.
