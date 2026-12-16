# Notas (app)

App de celular para dar nota nas músicas e ver os álbuns da planilha
`music_db_ratings`. É um site que se instala na tela inicial (PWA) e abre em
tela cheia, como um app.

- **Início**: quanto da planilha já tem nota, os álbuns pela metade
  ("Continuar avaliando") e os últimos álbuns com todas as músicas avaliadas.
- **Álbuns**: busca por álbum, artista, música, gênero, ano ou década; um
  álbum achado por uma música mostra o nome e a nota dela embaixo, e abre já
  com a música marcada. Filtros (todos / faltando / completos) e ordenação.
- **Álbum**: nota do álbum, barra de quanto falta e as músicas. Tocar numa
  música abre as notas; escolher uma salva na planilha e já pula para a
  próxima sem nota.
- **Números**: distribuição das notas, curiosidades, top artistas, melhores
  álbuns, gêneros, décadas e anos. Top artistas e melhores álbuns mostram os
  10 primeiros; "Ver mais" abre a lista de 20 em 20.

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
- A escala é de 0 a 5, de 0,25 em 0,25. Para usar outra, defina `RATING_MIN`, `RATING_MAX` e
  `RATING_STEP` na Vercel.
- Guarda uma cópia da planilha no celular (compactada, ~1 MB para 20 mil
  músicas): abre na hora com ela enquanto busca a versão nova, e continua
  mostrando essa cópia se a planilha não responder. Abrir o app sem internet
  nenhuma não funciona.

O app não tem login: quem tiver o link consegue ver e mudar as notas. Ele
pede aos buscadores para não indexar.

## Publicar na Vercel

O projeto na Vercel está ligado a este repositório (importado pelo painel,
com **Root Directory** `app`, plano **Hobby**, grátis): a própria Vercel
publica cada push na `main`.

O que a Vercel não tem como pegar do GitHub é a chave do Google. Ela vai na
variável `GCP_SA_JSON` do projeto (**Settings → Environment Variables**), de
um destes jeitos:

- **Colando** o conteúdo do JSON da conta de serviço (o arquivo
  `lastfm-to-sheets-….json`) e depois **Deployments → o último → Redeploy**.
- **Pela Action** `Send Google key to Vercel`, que copia o secret
  `GCP_SA_JSON` do GitHub, republica e confere que o app lê a planilha:
  1. Na Vercel: **Account Settings → Tokens → Create**; copie o token.
  2. No GitHub: **Settings → Secrets and variables → Actions → New repository
     secret**, nome `VERCEL_TOKEN`, valor o token.
  3. **Actions → Send Google key to Vercel → Run workflow**, com o nome do
     projeto como aparece na Vercel (padrão `music-ratings-db`).

O endereço do app fica no painel da Vercel (projeto → **Visit**). O
repositório é público e o app não tem login, então a Action não imprime o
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
MOCK_ALBUMS=1700 npm run mock   # idem, do tamanho da planilha de verdade
GCP_SA_JSON="$(cat ../lastfm-to-sheets-ed442fe7881c.json)" npm run dev   # planilha de verdade
npm test            # código da planilha contra uma API do Google simulada, e o formato compactado
```

`npm run icons` gera os PNGs do ícone a partir de `public/icon.svg`.
