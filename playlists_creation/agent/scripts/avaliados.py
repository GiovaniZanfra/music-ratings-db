"""Álbuns que já têm nota na planilha music_db_ratings (aba Albums), casados com os CSVs do RYM.

A planilha é lida pelo conector do Google Sheets; `sortear.py avaliados <saida.json>` transforma
essa leitura em agent/avaliados.csv (fora do git), e os sorteios usam o CSV.

O casamento devolve dois grupos:
- certos: mesmo álbum, ficam fora do sorteio;
- duvidosos: podem ser o mesmo (homônimo, grafia diferente); continuam elegíveis, com aviso se saírem.
"""
import csv
import difflib
import json
import re
import sys
import time
import unicodedata

VALIDADE_HORAS = 24
COMO_LER = (
    "Leia a aba inteira (range Albums!A:G) da planilha music_db_ratings pelo conector do Google Sheets, "
    "salve a saída em JSON e rode: python3 agent/scripts/sortear.py avaliados <saida.json>"
)
EDICAO = re.compile(
    r"remaster|re-master|remasteriz|deluxe|expanded|expandid|extended|edition|edicao|edicion|"
    r"anniversary|aniversari|bonus|reissue|definitive master|stereo mix|album mix"
)
VAZIAS = {"the", "and", "e", "his", "her", "a", "o", "os", "as"}


def simples(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).casefold().strip()


def colar(s):
    return re.sub(r"[\W_]+", "", s) or s


def titulo(album):
    """(título sem sufixo de edição nem pontuação, ano entre parênteses no título ou None)"""
    t, ano = simples(album), None
    m = re.search(r"\s*[(\[]((?:19|20)\d\d)[)\]]\s*$", t)
    if m and m.start():
        t, ano = t[: m.start()], int(m[1])
    t = re.sub(r"\s*[(\[]([^()\[\]]*)[)\]]", lambda m: "" if EDICAO.search(m[1]) else m[0], t)
    t = re.sub(r"\s+-\s+([^-]*)$", lambda m: "" if EDICAO.search(m[1]) else m[0], t)
    t = re.sub(r"^the\s+(?=\S)", "", t.replace("&", " and "))
    return colar(t), ano


def nomes(artista):
    todas = re.findall(r"\w+", simples(artista))
    return frozenset(p for p in todas if p not in VAZIAS) or frozenset(todas) or frozenset([simples(artista)])


def numero(v):
    try:
        return float(str(v).strip().replace(",", "."))
    except ValueError:  # vazio, "#DIV/0!"
        return None


def importar(origem, destino):
    dados = json.loads(origem.read_text(encoding="utf-8"))
    linhas = dados.get("values") or []
    faixa = re.search(r"!\$?A\$?1:\$?[A-Z]+\$?(\d+)$", dados.get("range", ""))
    if not faixa:
        sys.exit(f"faixa inesperada: {dados.get('range')!r}. {COMO_LER}")
    if len(linhas) >= int(faixa[1]):
        sys.exit(f"a leitura encheu a faixa {dados['range']}, então pode ter mais linhas. {COMO_LER}")
    cab = linhas[0] if linhas else []
    faltam = [c for c in ("AlbumName", "ArtistName", "RawScore", "FinalScore", "ReleaseYear") if c not in cab]
    if faltam:
        sys.exit(f"faltam colunas na leitura: {', '.join(faltam)}. {COMO_LER}")
    saida = []
    for linha in linhas[1:]:
        r = dict(zip(cab, linha))
        if r.get("AlbumName") and (numero(r.get("RawScore")) is not None or numero(r.get("FinalScore")) is not None):
            ano = numero(r.get("ReleaseYear"))
            saida.append([r.get("ArtistName", ""), r["AlbumName"], int(ano) if ano else ""])
    if not saida:
        sys.exit("nenhum álbum com nota na leitura; não gravei nada")
    with open(destino, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["artist", "album", "year"])
        w.writerows(saida)
    return len(saida), len(linhas) - 1


def ler(caminho):
    if not caminho.exists():
        sys.exit(f"não achei {caminho.name}, então não sei o que já tem nota. {COMO_LER}\n"
                 "(ou use --incluir-avaliados para sortear sem essa regra)")
    horas = (time.time() - caminho.stat().st_mtime) / 3600
    if horas > VALIDADE_HORAS:
        sys.exit(f"{caminho.name} tem {horas:.0f}h, pode estar desatualizado. {COMO_LER}")
    with open(caminho, newline="", encoding="utf-8") as f:
        return [(r["artist"], r["album"], int(r["year"]) if r["year"] else None) for r in csv.DictReader(f)]


def casar(notas, dfs):
    """(chaves certas, {chave duvidosa: descrição do item da planilha})"""
    rym = {}
    for df in dfs.values():
        for chave, ano, artista, album in zip(df.chave, df.year, df.artist, df.album):
            rym[chave] = (int(ano), nomes(artista), titulo(album)[0])
    certos, duvidosos = set(), {}
    for artista, album, ano in notas:
        quem = nomes(artista)
        tit, ano_tit = titulo(album)
        ano = ano_tit or ano
        perto = lambda a: ano is None or abs(a - ano) <= 1
        iguais, parciais, talvez = [], [], []
        for chave, (a, n, t) in rym.items():
            if t == tit:
                if n == quem:
                    iguais.append(chave)
                elif n < quem or quem < n:  # "Eno" x "Brian Eno", "billy woods" x "billy woods & Kenny Segal"
                    parciais.append(chave)
                elif (ano is not None and perto(a)) or len(tit) >= 12:  # PiL x Public Image Ltd.
                    talvez.append(chave)
            elif n == quem or n < quem or quem < n:
                contido = min(len(t), len(tit)) >= 4 and (t in tit or tit in t)
                if contido or difflib.SequenceMatcher(None, t, tit).ratio() >= 0.85:
                    talvez.append(chave)
        if len(iguais) > 1:  # homônimos/regravações: só o ano separa
            do_ano = [c for c in iguais if rym[c][0] == ano]
            certo = do_ano if len(do_ano) == 1 else []
            duvida = [] if certo else do_ano or iguais
        elif iguais:
            # o ano da planilha às vezes é o do relançamento; só pesa em disco homônimo do artista
            homonimo = tit == colar(re.sub(r"^the\s+", "", simples(artista).replace("&", " and ")))
            ok = perto(rym[iguais[0]][0]) or not homonimo
            certo, duvida = (iguais, []) if ok else ([], iguais)
        elif parciais:
            certo = parciais if len(parciais) == 1 and perto(rym[parciais[0]][0]) else []
            duvida = [] if certo else parciais
        else:
            certo, duvida = [], talvez
        certos.update(certo)
        for c in duvida:
            duvidosos.setdefault(c, f"{artista} – {album}" + (f" ({ano})" if ano else ""))
    return certos, {c: d for c, d in duvidosos.items() if c not in certos}
