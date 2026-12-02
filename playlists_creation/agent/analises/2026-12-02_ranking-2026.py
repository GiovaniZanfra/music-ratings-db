"""Ranking dos álbuns de 2026 com nota na planilha music_db_ratings (aba Albums).

Uso: python3 agent/analises/2026-12-02_ranking-2026.py <music_db_ratings.xlsx>
O xlsx é o export da planilha do Drive (não versionado).

Ano de lançamento = qualquer um destes sinais:
  1. ReleaseYear == 2026 na planilha (vem do Last.fm via enrich_albums.py)
  2. o álbum está no CSV do RYM com year == 2026 (match artista+álbum normalizado)
  3. a tag "2026" aparece no Genre (tags do Last.fm)
  4. confirmado por busca na web (MANUAL_2026, abaixo), para álbuns sem ano em lugar nenhum
"""
import re, sys, unicodedata
import pandas as pd

MANUAL_2026 = {  # (artista, álbum) -> fonte
    ('Drake', 'ICEMAN'): 'web: lançado 15/05/2026',
    ('Action Bronson', 'Planet Frog'): 'web: lançado 08/05/2026',
}
FILES = ['files/rym_top40_1970_2026_no_old_classical.csv', 'files/rym_top40_1970_2026_brazil.csv']


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\(.*?\)|\[.*?\]|- \d{4} remaster.*|deluxe.*|remaster.*', '', s)
    return re.sub(r'[^a-z0-9]', '', s)


x = pd.read_excel(sys.argv[1], sheet_name=None)
a = x['Albums'].dropna(subset=['AlbumName']).copy()
m = x['Music']
a['k'] = a.ArtistName.map(norm) + '|' + a.AlbumName.map(norm)
rym = pd.concat([pd.read_csv(f, encoding='utf-8-sig', usecols=['year', 'artist', 'album']) for f in FILES])
rym['k'] = rym.artist.map(norm) + '|' + rym.album.map(norm)
a['rym_year'] = a.k.map(rym.groupby('k').year.min())
a['tag26'] = a.Genre.fillna('').str.contains(r'\b2026\b')
a['manual'] = [MANUAL_2026.get((ar, al), '') for ar, al in zip(a.ArtistName, a.AlbumName)]
cov = m.groupby(['ArtistName', 'AlbumName']).agg(faixas=('TrackName', 'size'), avaliadas=('Rating', 'count')).reset_index()
a = a.merge(cov, on=['ArtistName', 'AlbumName'], how='left')

def fontes(r):
    f = []
    if r.ReleaseYear == 2026: f.append('planilha')
    if r.rym_year == 2026: f.append('RYM')
    if r.tag26: f.append('tag')
    if r.manual: f.append('web')
    return ', '.join(f)

a['fontes'] = a.apply(fontes, axis=1)
r = a[(a.fontes != '') & a.FinalScore.notna()].sort_values(['FinalScore', 'RawScore'], ascending=False).reset_index(drop=True)
r.index += 1
cols = ['ArtistName', 'AlbumName', 'FinalScore', 'RawScore', 'avaliadas', 'faixas', 'fontes', 'ReleaseYear']
print(r[cols].to_string())
print('\nsó pela coluna ReleaseYear:', (r.ReleaseYear == 2026).sum(), '| total:', len(r))
print('2026 sem nota:', len(a[(a.fontes != '') & a.FinalScore.isna()]))
