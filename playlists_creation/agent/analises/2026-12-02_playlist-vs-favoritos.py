"""Quão parecida a playlist da semana é com os álbuns de nota alta (FinalScore >= corte).

Uso: python3 agent/analises/2026-12-02_playlist-vs-favoritos.py <music_db_ratings.xlsx> [corte=8]
Similaridade = média dos 3 maiores Jaccards (genre+subgenre do RYM) contra os favoritos.
Percentil = posição desse score entre todos os álbuns do dataset (geral + Brasil).
"""
import json, sys, re, unicodedata
from collections import Counter
import numpy as np, pandas as pd
sys.argv += ['8'] if len(sys.argv) < 3 else []
corte = float(sys.argv[2])

def n(s):
    s = str(s)
    if not re.search(r'[぀-鿿]', s):
        s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    s = re.sub(r'\(.*?\)|\[.*?\]|- \d{4} remaster.*|deluxe.*|remaster.*', '', s.lower())
    s = re.sub(r'&|\band\b|\bthe\b|\be\b', ' ', s)
    return re.sub(r'[^\w]', '', s)

def artistas(s):
    return {n(p) for p in re.split(r'\s*(?:&|,| and | e | x | feat\.? | with )\s*', str(s)) if n(p)}

rym = pd.concat([pd.read_csv(f, encoding='utf-8-sig').assign(fonte=t) for f, t in
                 [('files/rym_top40_1970_2026_no_old_classical.csv', 'geral'), ('files/rym_top40_1970_2026_brazil.csv', 'brasil')]], ignore_index=True).fillna(0)
tags = [c for c in rym.columns if c.startswith(('genre_', 'subgenre_'))]
rym['k'] = rym.year.astype(str) + '|' + rym.artist.map(n) + '|' + rym.album.map(n)
rym = rym.drop_duplicates('k').reset_index(drop=True)

A = pd.read_excel(sys.argv[1], sheet_name='Albums').dropna(subset=['AlbumName'])
fav = A[A.FinalScore >= corte]
favset = [(n(al), artistas(ar), s) for ar, al, s in zip(fav.ArtistName, fav.AlbumName, fav.FinalScore)]
def nota(ar, al):
    for b, arts, s in favset:
        if b == n(al) and arts & artistas(ar): return s
rym['fav'] = [nota(a, b) for a, b in zip(rym.artist, rym.album)]
F = rym[rym.fav.notna()].drop_duplicates(['artist', 'album'])

X = rym[tags].to_numpy(int); XF = F[tags].to_numpy(int)
inter = X @ XF.T; union = X.sum(1)[:, None] + XF.sum(1)[None, :] - inter
J = np.where(union > 0, inter / np.maximum(union, 1), 0)
# não comparar um favorito com ele mesmo
same = rym.k.to_numpy()[:, None] == F.k.to_numpy()[None, :]
J[same] = 0
rym['score'] = np.sort(J, 1)[:, ::-1][:, :3].mean(1)
rym['pct'] = rym.score.rank(pct=True) * 100
rym['viz'] = [F.iloc[i].artist + ' – ' + F.iloc[i].album + f' ({F.iloc[i].fav:.0f})' for i in J.argmax(1)]

e = json.load(open('agent/sorteios/2026-12-01/estado.json'))
keys = [f"{d['year']}|{n(d['artist'])}|{n(d['album'])}" for d in e['escolhidos']]
P = rym.set_index('k').loc[keys].reset_index()
print(f'favoritos (nota >= {corte:.0f}): {len(fav)} na planilha, {len(F)} achados no RYM')
print(f"score médio: playlist {P.score.mean():.3f} | dataset {rym.score.mean():.3f} | top 5% do dataset {rym.score.quantile(.95):.3f}")
print(f"percentil mediano da playlist: {P.pct.median():.0f}")
for r in P.sort_values('score', ascending=False).itertuples():
    print(f"{r.score:.3f} p{r.pct:>3.0f}  {r.artist} – {r.album} ({r.year})  ~ {r.viz}")

def gen(df):
    c = Counter()
    for _, r in df.iterrows():
        c.update(t[6:] for t in tags if t.startswith('genre_') and r[t])
    return c
gf, gp = gen(F), gen(P)
print('\ngêneros mais comuns nos favoritos:', ', '.join(f'{g} ({c})' for g, c in gf.most_common(15)))
print('gêneros da playlist que aparecem nos favoritos:', sum(1 for g in gp if g in gf), 'de', len(gp))
