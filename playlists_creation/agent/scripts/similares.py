"""Candidatos parecidos com os favoritos (FinalScore >= corte) que ainda não estão na planilha.

Uso: python3 agent/scripts/similares.py <music_db_ratings.xlsx> [--corte 9] [--top 40] [--excluir "a|b" ...]
Similaridade: Jaccard em genre_* + subgenre_* (OHE dos CSVs do RYM). Score do candidato =
média dos 3 maiores Jaccards contra os favoritos. Exclui álbum que já está na aba Albums/Music
(match artista+álbum normalizado) que já tenha nota de álbum (FinalScore) e álbum que já saiu em sorteio
(historico.csv). Álbum que está na planilha sem nota continua elegível (coluna `na_planilha`).
"""
import argparse, re, unicodedata
import numpy as np, pandas as pd

p = argparse.ArgumentParser(); p.add_argument('xlsx'); p.add_argument('--corte', type=float, default=9)
p.add_argument('--top', type=int, default=40); p.add_argument('--k', type=int, default=3)
p.add_argument('--csv', help='salva todos os álbuns com score nesse caminho')
args = p.parse_args()

def n(s):
    s = str(s)
    if not re.search(r'[぀-鿿]', s):
        s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    s = re.sub(r'\(.*?\)|\[.*?\]|- \d{4} remaster.*|deluxe.*|remaster.*', '', s.lower())
    s = re.sub(r'&|\band\b|\bthe\b|\be\b', ' ', s)
    return re.sub(r'[^\w]', '', s)


def artistas(s):
    # 'JPEGMAFIA & Danny Brown' -> {'jpegmafia', 'dannybrown'}
    return {n(p) for p in re.split(r'\s*(?:&|,| and | e | x | feat\.? | with )\s*', str(s)) if n(p)}

frames = []
for f, fonte in [('files/rym_top40_1970_2026_no_old_classical.csv', 'geral'), ('files/rym_top40_1970_2026_brazil.csv', 'brasil')]:
    d = pd.read_csv(f, encoding='utf-8-sig'); d['fonte'] = fonte; frames.append(d)
rym = pd.concat(frames, ignore_index=True).fillna(0)
tag_cols = [c for c in rym.columns if c.startswith(('genre_', 'subgenre_'))]
rym['k'] = rym.artist.map(n) + '|' + rym.album.map(n)
rym['ka'] = rym.artist.map(n)
rym = rym.drop_duplicates(['year', 'k'])

x = pd.read_excel(args.xlsx, sheet_name=None)
A = x['Albums'].dropna(subset=['AlbumName']); M = x['Music']
def indice(D):
    idx = {}  # álbum normalizado -> conjunto de artistas
    for ar, al in zip(D.ArtistName, D.AlbumName):
        idx.setdefault(n(al), set()).update(artistas(ar))
    return idx

com_nota, na_planilha = indice(A[A.FinalScore.notna()]), indice(pd.concat([A, M]))

def mesmo_artista(xs, ys):
    # tolera 'Eno' x 'Brian Eno', 'Racionais' x 'Racionais MC's'
    return any(x == y or (min(len(x), len(y)) >= 3 and (x in y or y in x)) for x in xs for y in ys)


def bate(idx, artist, album):
    arts = idx.get(n(album))
    return bool(arts) and mesmo_artista(arts, artistas(artist))
fav = A[A.FinalScore >= args.corte]
hist = pd.read_csv('agent/sorteios/historico.csv')
drawn = set(hist.artist.map(n) + '|' + hist.album.map(n))

favn = {(n(al), frozenset(artistas(ar))) for ar, al in zip(fav.ArtistName, fav.AlbumName)}
rym['fav'] = [any(b == n(al) and mesmo_artista(arts, artistas(ar)) for b, arts in favn) for ar, al in zip(rym.artist, rym.album)]
F = rym[rym.fav].drop_duplicates('k')
X = rym[tag_cols].to_numpy(bool); XF = F[tag_cols].to_numpy(bool)
inter = X.astype(int) @ XF.T.astype(int)
union = X.sum(1)[:, None] + XF.sum(1)[None, :] - inter
J = np.where(union > 0, inter / np.maximum(union, 1), 0)
top = np.sort(J, 1)[:, ::-1][:, :args.k]
rym['score'] = top.mean(1)
rym['parecido_com'] = [F.iloc[i].artist + ' – ' + F.iloc[i].album for i in J.argmax(1)]

def tags(r):
    return ', '.join(c.split('_', 1)[1] for c in tag_cols if c.startswith('genre_') and r[c])

rym['ouvido'] = [bate(com_nota, a, b) for a, b in zip(rym.artist, rym.album)]
rym['na_planilha'] = [bate(na_planilha, a, b) for a, b in zip(rym.artist, rym.album)]
c = rym[~rym.ouvido & ~rym.k.isin(drawn)].sort_values('score', ascending=False)
c = c.drop_duplicates('ka')  # um álbum por artista
c['generos'] = c.apply(tags, axis=1)
print(f'favoritos (FinalScore >= {args.corte}) na planilha: {len(fav)} | achados no RYM: {len(F)}')
print(f'candidatos sem nota de álbum: {len(c)}')
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 60)
print(c.head(args.top)[['fonte', 'year', 'position', 'artist', 'album', 'rating', 'score', 'na_planilha', 'generos', 'parecido_com']].to_string(index=False))
if args.csv:
    rym[['fonte', 'year', 'position', 'artist', 'album', 'rating', 'score', 'ouvido', 'na_planilha', 'fav', 'parecido_com']].to_csv(args.csv, index=False)
