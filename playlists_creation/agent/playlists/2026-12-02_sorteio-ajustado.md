# Playlist da semana: sorteio de 01/12 cruzado com as suas notas

> **Revisão (02/12):** a regra certa é tirar só o álbum que já tem **nota de álbum** (`FinalScore`) na planilha, de preferência com mais de 50% das faixas avaliadas. Não basta estar na planilha.
> Com isso, **nenhum álbum sai**: o único com nota de álbum é Sufjan Stevens & Angelo De Augustine – A Beginner's Mind (nota 5, só 4/14 faixas avaliadas = 29%).
> Os outros quatro que eu tinha tirado não têm nota de álbum: Eno – Here Come the Warm Jets (1/18 faixas avaliadas), Fishmans, Iggy Pop e Wire (0 faixas avaliadas).
> **A playlist final é o sorteio original** (`agent/sorteios/2026-12-01/sorteio.md`). Os substitutos abaixo ficam de **reserva**, em ordem: Aldous Harding – Train on the Island (2026) entra primeiro se você quiser tirar o Sufjan.
> O texto abaixo é a primeira versão, com a regra errada (tirava qualquer álbum ouvido), e fica só como registro.

---


## Critério

- **Base:** o sorteio `agent/sorteios/2026-12-01` (15 do geral + 5 do Brasil, aleatório).
- **Cruzamento com a planilha `music_db_ratings`** (export de 02/12/2026, último play em 28/11): saiu todo álbum que já aparece nas abas `Albums` ou `Music`, com ou sem nota. O match aceita `&`/`and`, "The" e artista em colaboração.
- **Substitutos curados, sem sorteio:** foi pedido trocar por álbuns parecidos com os seus favoritos, então aqui não vale a regra do "tira X" do sorteio, que sorteia do mesmo pool.
  - Parecido = Jaccard em genre+subgenre do RYM contra os seus 42 álbuns com `FinalScore` ≥ 9 (34 achados no RYM). Script: `agent/scripts/similares.py`.
  - Filtros: álbum não pode estar na planilha nem em sorteio anterior, e evitei artista que você avaliou mal.
  - Como o chart de 2026 no CSV é de meados do ano, os lançamentos de 2026 fora dele foram buscados em listas de fim de ano.

## Saíram (já ouvidos)

| Álbum | Na planilha |
|---|---|
| Brian Eno – Here Come the Warm Jets (1974) | 18 faixas, 466 plays |
| Fishmans – 宇宙 日本 世田谷 (1997) | 8 faixas, 51 plays |
| Iggy Pop – The Idiot (1977) | 8 faixas, 31 plays |
| Sufjan Stevens & Angelo De Augustine – A Beginner's Mind (2021) | nota 5 |
| Wire – 154 (1979) | 2 faixas, 2 plays |

## Entraram

| Álbum | RYM | Por quê |
|---|---|---|
| Aldous Harding – Train on the Island (2026) | fora do CSV (lançado 08/05/2026, Metacritic 85, top 3 de Uncut e Mojo) | art-folk; puxa Purple Mountains, Elliott Smith e Phoebe Bridgers |
| Women – Public Strain (2010) | #20 de 2010, 3.77 | indie rock/post-punk ruidoso; Mitski e Loveless (e ocupa o espaço do Wire) |
| A Tribe Called Quest – We Got It From Here… Thank You 4 Your Service (2016) | #5 de 2016, 4.05 | conscious hip hop/jazz rap; To Pimp a Butterfly |
| Elliott Smith – Roman Candle (1994) | #28 de 1994, 3.86 | maior similaridade do dataset; Either/Or é nota 10, e você já deu 7 pro XO |
| Consciência Humana – Entre a adolescência e o crime (1997) | #24 BR de 1997, 3.91 | rap nacional; seus dois Racionais com 9 e 10 |

## Lista final

| # | Ano | Artista – Álbum | Gêneros |
|---|---|---|---|
| 1 | 2026 | Aldous Harding – Train on the Island 🆕 | art folk |
| 2 | 1984 | Metal Church – Metal Church | heavy metal, us power metal |
| 3 | 2010 | Women – Public Strain 🆕 | indie rock, post punk |
| 4 | 1998 | Gorguts – Obscura | avant garde metal, dissonant death metal |
| 5 | 1978 | Harold Budd – The Pavilion of Dreams | ambient, new age, post minimalism |
| 6 | 2007 | Insect Warfare – World Extermination | grindcore |
| 7 | 2016 | A Tribe Called Quest – We Got It From Here… Thank You 4 Your Service 🆕 | conscious hip hop, jazz rap |
| 8 | 2016 | Big Thief – Masterpiece | indie rock |
| 9 | 1994 | Elliott Smith – Roman Candle 🆕 | indie folk, singer-songwriter |
| 10 | 2006 | The Arrogant Sons of Bitches – Three Cheers for Disappointment | ska punk, skate punk |
| 11 | 2024 | Cindy Lee – Diamond Jubilee | hypnagogic pop, psychedelic pop |
| 12 | 1998 | Sunny Day Real Estate – How It Feels to Be Something On | midwest emo, indie rock |
| 13 | 2016 | Bruno Pernadas – Those Who Throw Objects at the Crocodiles Will Be Asked to Retrieve Them | art pop, jazz pop |
| 14 | 1997 | Consciência Humana – Entre a adolescência e o crime 🆕 | conscious/hardcore hip hop |
| 15 | 2022 | Danger Mouse & Black Thought – Cheat Codes | conscious hip hop |
| 16 | 2020 | Astrophysics – Apathy | synthpop, synthwave |
| 17 | 2002 | Stela Campos – Fim de semana | alternative rock, art pop |
| 18 | 1971 | Roberto Carlos – Roberto Carlos | blue eyed soul, mpb |
| 19 | 1980 | Grupo Fundo de Quintal – Samba é no Fundo de Quintal | pagode |
| 20 | 1982 | Lulu Santos – Tempos modernos | new wave, pop rock |

```text
Aldous Harding - Train on the Island (2026)
Metal Church - Metal Church (1984)
Women - Public Strain (2010)
Gorguts - Obscura (1998)
Harold Budd - The Pavilion of Dreams (1978)
Insect Warfare - World Extermination (2007)
A Tribe Called Quest - We Got It From Here… Thank You 4 Your Service (2016)
Big Thief - Masterpiece (2016)
Elliott Smith - Roman Candle (1994)
The Arrogant Sons of Bitches - Three Cheers for Disappointment (2006)
Cindy Lee - Diamond Jubilee (2024)
Sunny Day Real Estate - How It Feels to Be Something On (1998)
Bruno Pernadas - Those Who Throw Objects at the Crocodiles Will Be Asked to Retrieve Them (2016)
Consciência Humana - Entre a adolescência e o crime (1997)
Danger Mouse & Black Thought - Cheat Codes (2022)
Astrophysics - Apathy (2020)
Stela Campos - Fim de semana (2002)
Roberto Carlos - Roberto Carlos (1971)
Grupo Fundo de Quintal - Samba é no Fundo de Quintal (1980)
Lulu Santos - Tempos modernos (1982)
```

## O que ficou de fora

- **Já ouvidos, mesmo sendo de 2026 e parecidos com seus favoritos:** Armand Hammer – Snakes & Ladders (nov/2026) e Phoebe Bridgers – Lost Weekend (2026).
- **Reservas:** Beck – Ride Lonesome (set/2026, chamber pop; ficou de fora pra não ter três discos tristes de violão), Raul Seixas – Gita, The Mountain Goats – All Hail West Texas, Dinosaur Jr – You're Living All Over Me (você deu 5 pro Without a Sound).
- **Descartados mesmo com score alto:** Pavement – Slanted and Enchanted, JPEGMAFIA & Danny Brown – Scaring the Hoes e Songs: Ohia – Magnolia Electric Co. Os três já estão na planilha com outro nome.
- **Mantidos sem filtro de gosto:** os 15 sorteados não ouvidos ficaram, inclusive metal e grindcore, que não aparecem nos seus favoritos. O sorteio existe justamente pra tirar da bolha.
- **Limitação:** "já ouviu" depende do que está no Last.fm/planilha desde jun/2025. Disco que você ouviu antes disso não aparece.
