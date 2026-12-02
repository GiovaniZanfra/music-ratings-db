# Playlist da semana (sorteio 2026-12-01) × seus álbuns de nota 8–10

Script: `2026-12-02_playlist-vs-favoritos.py`. Similaridade = média dos 3 maiores Jaccards (genre+subgenre do RYM) contra os 75 favoritos (nota >= 8) que foram achados no RYM. Percentil = posição entre todos os álbuns do dataset. A métrica é calculada no dataset e não é ranking do RYM.

**Conclusão:** a playlist é só um pouco mais parecida com os seus favoritos do que um álbum aleatório do arquivo (score médio 0.123 contra 0.114, percentil mediano 64). Quatro álbuns são bem parecidos (Big Thief, Cindy Lee, Sufjan, Sunny Day Real Estate) e cinco não têm nenhum gênero em comum com os favoritos (Metal Church, Gorguts, Insect Warfare, Astrophysics, Fundo de Quintal). É o esperado de um sorteio aleatório.

```text
favoritos (nota >= 8): 105 na planilha, 75 achados no RYM
score médio: playlist 0.123 | dataset 0.114 | top 5% do dataset 0.290
percentil mediano da playlist: 64
0.337 p 98  Big Thief – Masterpiece (2016)  ~ Purple Mountains – Purple Mountains (10)
0.244 p 90  Cindy Lee – Diamond Jubilee (2024)  ~ Mitski – Bury Me at Makeout Creek (9)
0.233 p 88  Sufjan Stevens & Angelo De Augustine – A Beginner's Mind (2021)  ~ Phoebe Bridgers – Punisher (9)
0.190 p 80  Sunny Day Real Estate – How It Feels to Be Something On (1998)  ~ Wilco – Yankee Hotel Foxtrot (8)
0.179 p 77  Lulu Santos – Tempos modernos (1982)  ~ Blondie – Parallel Lines (8)
0.175 p 76  Eno – Here Come the Warm Jets (1974)  ~ Radiohead – Kid A (9)
0.169 p 75  Iggy Pop – The Idiot (1977)  ~ Black Country, New Road – For the First Time (8)
0.160 p 72  Bruno Pernadas – Those Who Throw Objects at the Crocodiles Will Be Asked to Retrieve Them (2016)  ~ Ana Frango Elétrico – Little Electric Chicken Heart (8)
0.159 p 71  Roberto Carlos – Roberto Carlos (1971)  ~ Jorge Ben – A Tábua de Esmeralda (9)
0.143 p 65  Danger Mouse & Black Thought – Cheat Codes (2022)  ~ Sabotage – Rap é compromisso (8)
0.137 p 63  Fishmans – 宇宙 日本 世田谷 (1997)  ~ Fishmans – Long Season (8)
0.130 p 59  Stela Campos – Fim de semana (2002)  ~ Gorillaz – Plastic Beach (8)
0.112 p 51  Wire – 154 (1979)  ~ my bloody valentine – Loveless (10)
0.058 p 33  Harold Budd – The Pavilion of Dreams (1978)  ~ David Bowie – Low (8)
0.028 p 25  The Arrogant Sons of Bitches – Three Cheers for Disappointment (2006)  ~ Planet Hemp – A invasão do sagaz homem fumaça (8)
0.000 p 12  Metal Church – Metal Church (1984)  ~ David Bowie – The Rise and Fall of Ziggy Stardust and The Spiders From Mars (10)
0.000 p 12  Gorguts – Obscura (1998)  ~ David Bowie – The Rise and Fall of Ziggy Stardust and The Spiders From Mars (10)
0.000 p 12  Insect Warfare – World Extermination (2007)  ~ David Bowie – The Rise and Fall of Ziggy Stardust and The Spiders From Mars (10)
0.000 p 12  Astrophysics – Apathy (2020)  ~ David Bowie – The Rise and Fall of Ziggy Stardust and The Spiders From Mars (10)
0.000 p 12  Grupo Fundo de Quintal – Samba é no Fundo de Quintal (1980)  ~ David Bowie – The Rise and Fall of Ziggy Stardust and The Spiders From Mars (10)

gêneros mais comuns nos favoritos: singer_songwriter (12), art_rock (11), mpb (9), indie_rock (7), conscious_hip_hop (7), hardcore_hip_hop (7), experimental_hip_hop (7), experimental_rock (5), alternative_rock (5), slacker_rock (4), chamber_pop (4), pop_rock (3), progressive_rock (3), folk_rock (3), indie_folk (3)
gêneros da playlist que aparecem nos favoritos: 17 de 37
```
