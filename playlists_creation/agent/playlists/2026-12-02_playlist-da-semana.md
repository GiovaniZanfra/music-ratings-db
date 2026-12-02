# Playlist da semana (02/12/2026): sorteio de 01/12 + trocas pelo seu gosto

Versão final. Substitui `2026-12-02_sorteio-ajustado.md`.

## Critério

- **Base:** o sorteio `agent/sorteios/2026-12-01`. Nenhum dos sorteados tem nota de álbum com mais de 50% das faixas avaliadas, então nenhum saiu por esse motivo.
- **Trocas:** Cindy Lee saiu a seu pedido, e o lugar foi pra reserva que mais diversifica (new wave), já que a lista tem bastante folk e rap. Além dele, saíram os 7 menos parecidos com os seus álbuns de nota 8 a 10, conforme `agent/analises/2026-12-02_playlist-vs-favoritos.md`. Saíram 5 do geral e 2 do Brasil, e entraram 5 do geral e 2 do Brasil.
- **De onde vieram os substitutos:** `agent/scripts/similares.py --corte 8`. A similaridade é o Jaccard em genre+subgenre do RYM contra os 76 favoritos de nota 8 ou mais achados no RYM.
  - Elegível: álbum sem nota de álbum e que não saiu em sorteio anterior. Preferi álbum que nem está na planilha, pra ser descoberta.
  - Evitei repetir gênero e artista.
  - Aldous Harding é de 2026 e não está no CSV (o chart de 2026 é de meados do ano), então foi escolha manual.
- **Resultado:** a similaridade média com os favoritos subiu de 0.124 (sorteio puro, percentil mediano 64) para 0.252 (percentil mediano 79). A média do dataset é 0.120. Essa conta não inclui o Aldous Harding, que não tem tags no CSV.

## Trocas

| Saiu | Entrou | Score | Parecido com |
|---|---|---|---|
| Metal Church – Metal Church (1984) | Bob Dylan – Blood on the Tracks (1975), #2 do ano, 4.16 | 0.395 | Belchior – Alucinação |
| Gorguts – Obscura (1998) | A Tribe Called Quest – We Got It From Here… (2016), #5, 4.05 | 0.374 | Kendrick Lamar – To Pimp a Butterfly |
| Harold Budd – The Pavilion of Dreams (1978) | Beach House – 7 (2018), #38, 3.67 | 0.368 | Beach House – Depression Cherry |
| Insect Warfare – World Extermination (2007) | Little Simz – Grey Area (2019), #12, 3.81 | 0.389 | Tyler, The Creator – Call Me If You Get Lost |
| The Arrogant Sons of Bitches – Three Cheers for Disappointment (2006) | Aldous Harding – Train on the Island (2026), fora do CSV | — | art folk; Purple Mountains, Elliott Smith, Phoebe Bridgers |
| Astrophysics – Apathy (2020) | Thaíde & DJ Hum – Preste atenção (1996), #30 BR, 3.61 | 0.487 | Sabotage – Rap é compromisso |
| Grupo Fundo de Quintal – Samba é no Fundo de Quintal (1980) | Ivan Lins – Modo livre (1974), #10 BR, 3.79 | 0.403 | Ana Frango Elétrico – Little Electric Chicken Heart |
| Cindy Lee – Diamond Jubilee (2024) — *pedido seu* | Elvis Costello – This Year's Model (1978), #23, 3.79 | 0.369 | Blondie – Parallel Lines |

## Lista final

```text
Fishmans - 宇宙 日本 世田谷 (1997)
Bob Dylan - Blood on the Tracks (1975)
Wire - 154 (1979)
A Tribe Called Quest - We Got It From Here… Thank You 4 Your Service (2016)
Beach House - 7 (2018)
Little Simz - Grey Area (2019)
Iggy Pop - The Idiot (1977)
Big Thief - Masterpiece (2016)
Sufjan Stevens & Angelo De Augustine - A Beginner's Mind (2021)
Aldous Harding - Train on the Island (2026)
Elvis Costello - This Year's Model (1978)
Sunny Day Real Estate - How It Feels to Be Something On (1998)
Bruno Pernadas - Those Who Throw Objects at the Crocodiles Will Be Asked to Retrieve Them (2016)
Eno - Here Come the Warm Jets (1974)
Danger Mouse & Black Thought - Cheat Codes (2022)
Thaíde & DJ Hum - Preste atenção (1996)
Stela Campos - Fim de semana (2002)
Roberto Carlos - Roberto Carlos (1971)
Ivan Lins - Modo livre (1974)
Lulu Santos - Tempos modernos (1982)
```

## Reservas e o que ficou de fora

- **Score alto, mas você já ouviu (estão na planilha sem nota):** David Bowie – "Heroes" (0.66, o mais parecido de todos), The Mountain Goats – Tallahassee, Brian Eno – Before and After Science, Sessa – Pequena vertigem de amor e Chico Buarque – Construção. Ficaram de fora porque a ideia era descobrir disco novo. Se quiser, entram.
- **Reservas que nem estão na planilha:** RZO – Todos são manos, Xis – Seja como for, Racionais MC's – Raio X Brasil, Elliott Smith – Roman Candle, Songs: Ohia – Didn't It Rain e Beck – Ride Lonesome (2026, fora do CSV).
- **Agora são 4 discos de rap** (ATCQ, Little Simz, Cheat Codes e Thaíde). Faz sentido, porque conscious, hardcore e experimental hip hop estão entre os gêneros mais comuns nos seus favoritos.
