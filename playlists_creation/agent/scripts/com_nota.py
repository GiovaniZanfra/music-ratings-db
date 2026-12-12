#!/usr/bin/env python3
"""Quais álbuns dos CSVs do RYM já estão na planilha music_db_ratings, e com nota.

Uso (a partir de playlists_creation/):
  python3 agent/scripts/com_nota.py <music_db_ratings.xlsx> [--saida arquivo.csv]

O xlsx é o export da planilha inteira (abas Music e Albums), baixado do Drive.
Situação de cada álbum da planilha:
- nota: linha da aba Albums com FinalScore ou RawScore preenchido;
- parcial: sem nota de álbum, mas com alguma faixa avaliada;
- ouvido: está na aba Music, sem nenhuma avaliação.

Casamento RYM x planilha:
- álbum: sem acento, sem pontuação, sem sufixo de edição no fim ("(2009
  Remaster)", "- Deluxe Edition", "[Expanded]"...);
- artista: um nome (o RYM separa colaborações com " / ") igual ao do outro
  lado, ou contido nele palavra por palavra ("Eno" ~ "Brian Eno", "D2" ~
  "Marcelo D2"), sem acento e sem "The";
- homônimo no RYM (mesmo artista+álbum em anos diferentes): fica o ano que
  bate com ReleaseYear da planilha; sem ano que bata, marca todos e avisa;
- o resto vai pra lista de dúvidas (título parecido do mesmo artista, ou
  mesmo título com artista diferente), pra decidir à mão em
  com_nota_ajustes.csv: "ligar" força o par, "separar" desfaz.
Sai: csv com a chave do RYM (a mesma do sortear.py) e a situação.
"""
import argparse
import csv
import difflib
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sortear import carregar  # noqa: E402  (mesma chave de álbum do sorteio)

AJUSTES = Path(__file__).resolve().parent / "com_nota_ajustes.csv"
ORDEM = {"nota": 0, "parcial": 1, "ouvido": 2}

EDICAO = re.compile(
    r"""(?:\s+[-–]\s*[^-–()\[\]]*\b(?:remaster\w*|deluxe|edition|edi[çc][ãa]o|expanded|anniversary
          |anivers[áa]rio|bonus|legacy|reissue|version|mono|stereo|remix(?:ed)?)\b[^-–()\[\]]*
        | \s*[(\[][^()\[\]]*\b(?:remaster\w*|deluxe|edition|edi[çc][ãa]o|expanded|anniversary
          |anivers[áa]rio|bonus|legacy|reissue|mono|stereo|\d{4})\b[^()\[\]]*[)\]]
    )\s*$""",
    re.IGNORECASE | re.VERBOSE,
)


def sem_acento(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c))


def limpa(s):
    s = sem_acento(s).casefold().replace("&", " and ")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def chave_album(titulo):
    t, antes = str(titulo), None
    while t != antes:
        antes, t = t, EDICAO.sub("", t).strip()
    return limpa(t or antes)


def nomes_artista(nome):
    partes = re.split(r"\s+/\s+|\s*;\s*|,\s+|\s+(?:&|feat\.?|ft\.?|with|x)\s+", str(nome))
    out = set()
    for p in [str(nome)] + partes:
        k = re.sub(r"^the ", "", limpa(p))
        if k:
            out.add(k)
    return out


def mesmo_artista(a, b):
    """a, b: conjuntos de nomes_artista. Igual, ou um contido no outro palavra por palavra."""
    if a & b:
        return True
    return any(set(x.split()) <= set(y.split()) or set(y.split()) <= set(x.split()) for x in a for y in b)


def ler_planilha(xlsx):
    x = pd.ExcelFile(xlsx)
    music, albums = x.parse("Music"), x.parse("Albums")
    albums["nota"] = albums.FinalScore.fillna(albums.RawScore)
    faixas = (music.groupby(["ArtistName", "AlbumName"])
              .agg(faixas=("TrackName", "size"), avaliadas=("Rating", lambda s: s.notna().sum()))
              .reset_index())
    cols = ["ArtistName", "AlbumName", "RawScore", "FinalScore", "nota", "ReleaseYear"]
    p = faixas.merge(albums[cols].drop_duplicates(["ArtistName", "AlbumName"]),
                     on=["ArtistName", "AlbumName"], how="left")
    # nota sem par na aba Music (não deveria acontecer, mas não deixa escapar)
    orfas = albums[albums.nota.notna()].merge(faixas, on=["ArtistName", "AlbumName"], how="left", indicator=True)
    orfas = orfas[orfas._merge == "left_only"]
    if len(orfas):
        p = pd.concat([p, orfas[cols].assign(faixas=0, avaliadas=0)], ignore_index=True)
    p["situacao"] = "ouvido"
    p.loc[p.avaliadas > 0, "situacao"] = "parcial"
    p.loc[p.nota.notna(), "situacao"] = "nota"
    return p.reset_index(drop=True)


def ler_ajustes(path=AJUSTES):
    ligar, separar = {}, set()
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                par = (r["planilha_artista"], r["planilha_album"])
                if r["acao"] == "ligar":
                    ligar.setdefault(par, []).append(r["chave"])
                elif r["acao"] == "separar":
                    separar.add((*par, r["chave"]))
    return ligar, separar


def casar(planilha, dfs, ajustes=None):
    ligar, separar = ajustes if ajustes is not None else ler_ajustes()
    # só as colunas de identificação: com as ~1300 de gênero, cada .loc/iterrows fica lento
    rym = pd.concat([df[["chave", "year", "artist", "album"]].assign(fonte=f) for f, df in dfs.items()],
                    ignore_index=True)
    rym = rym.drop_duplicates("chave").set_index("chave", drop=False)  # o mesmo álbum nos dois arquivos
    rym["k_album"] = rym.album.map(chave_album)
    rym["k_artistas"] = rym.artist.map(nomes_artista)
    por_album = {k: g for k, g in rym.groupby("k_album")}
    por_palavra = {}  # palavra do nome do artista -> chaves, pra não varrer o RYM inteiro
    for c, nomes in zip(rym.chave, rym.k_artistas):
        for w in {w for n in nomes for w in n.split()}:
            por_palavra.setdefault(w, set()).add(c)

    vazio = rym.iloc[:0]
    achados, duvidas = [], []
    for _, s in planilha.iterrows():
        par = (s.ArtistName, s.AlbumName)
        ka, arts = chave_album(s.AlbumName), nomes_artista(s.ArtistName)
        mesmo_titulo = por_album.get(ka, vazio)
        # listas de bool explícitas: uma Series vazia em df[...] viraria seleção de colunas
        cand = mesmo_titulo.loc[[mesmo_artista(a, arts) and (s.ArtistName, s.AlbumName, c) not in separar
                                 for a, c in zip(mesmo_titulo.k_artistas, mesmo_titulo.chave)]]
        if par in ligar:
            cand = pd.concat([cand, rym.loc[ligar[par]]]).drop_duplicates("chave")
        if s.situacao != "ouvido" and par not in ligar:
            for _, r in mesmo_titulo.drop(cand.index).iterrows():
                if (s.ArtistName, s.AlbumName, r.chave) not in separar and len(ka) >= 4:
                    duvidas.append(f"mesmo título, outro artista: planilha '{s.ArtistName} – {s.AlbumName}' "
                                   f"({s.situacao}) ~ RYM '{r.artist} – {r.album} ({r.year})' [{r.chave}]")
            if cand.empty:
                perto = rym.loc[sorted(set().union(*(por_palavra.get(w, set()) for n in arts for w in n.split())))]
                mesmo = perto.loc[[mesmo_artista(a, arts) for a in perto.k_artistas]]
                for _, r in mesmo.iterrows():
                    parecido = difflib.SequenceMatcher(None, ka, r.k_album).ratio() >= 0.8 or (
                        len(ka) >= 4 and (ka in r.k_album or r.k_album in ka))
                    if parecido and (s.ArtistName, s.AlbumName, r.chave) not in separar:
                        duvidas.append(f"título parecido: planilha '{s.ArtistName} – {s.AlbumName}' "
                                       f"({s.situacao}) ~ RYM '{r.artist} – {r.album} ({r.year})' [{r.chave}]")
        if cand.empty:
            continue
        if len(cand) > 1 and par not in ligar:
            if pd.notna(s.ReleaseYear) and (cand.year == int(s.ReleaseYear)).any():
                cand = cand[cand.year == int(s.ReleaseYear)]
            elif s.situacao != "ouvido":
                duvidas.append(f"homônimo sem ano que bata: planilha '{s.ArtistName} – {s.AlbumName}' "
                               f"(ano {s.ReleaseYear}) marcou {', '.join(cand.chave)}")
        for _, r in cand.iterrows():
            achados.append({
                "chave": r.chave, "fonte": r.fonte, "year": r.year, "artist": r.artist, "album": r.album,
                "situacao": s.situacao, "nota_final": s.FinalScore, "nota_raw": s.RawScore,
                "faixas_avaliadas": f"{int(s.avaliadas)}/{int(s.faixas)}",
                "planilha_artista": s.ArtistName, "planilha_album": s.AlbumName,
            })
    out = pd.DataFrame(achados)
    if not out.empty:
        # se duas grafias da planilha caem no mesmo álbum, vale a mais avaliada
        out = (out.assign(o=out.situacao.map(ORDEM)).sort_values("o").drop_duplicates("chave")
               .drop(columns="o").reset_index(drop=True))
    return out, duvidas


def situacoes(xlsx):
    """chave do RYM -> 'nota' / 'parcial' / 'ouvido' (só os que estão na planilha)."""
    out, _ = casar(ler_planilha(xlsx), carregar())
    return dict(zip(out.chave, out.situacao))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx", type=Path)
    ap.add_argument("--saida", type=Path)
    a = ap.parse_args()
    planilha = ler_planilha(a.xlsx)
    out, duvidas = casar(planilha, carregar())
    print("planilha: " + ", ".join(f"{n} {s}" for s, n in planilha.situacao.value_counts().items()))
    print("no RYM: " + ", ".join(f"{n} {s}" for s, n in out.situacao.value_counts().items()))
    print(out.groupby(["fonte", "situacao"]).size().to_string())
    if duvidas:
        print(f"\n{len(duvidas)} casos pra olhar à mão (decida em {AJUSTES.name}):")
        print("\n".join(f"- {d}" for d in duvidas))
    if a.saida:
        out.to_csv(a.saida, index=False, encoding="utf-8")
        print(f"\n[salvo em {a.saida}]")


if __name__ == "__main__":
    main()
