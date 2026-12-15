import { isComplete, scaleValues } from "./albums";
import type { Album, Library, Track } from "./types";

const mean = (xs: number[]) => (xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : null);

function stdev(xs: number[]): number {
  const m = mean(xs) ?? 0;
  return Math.sqrt(xs.reduce((s, x) => s + (x - m) ** 2, 0) / xs.length);
}

export type Group = { key: string; count: number; scored: number; avg: number | null };

/** Albums per key (genre, decade, artist...), with the mean album score. */
function groupBy(albums: Album[], keys: (a: Album) => string[]): Group[] {
  const map = new Map<string, { count: number; scores: number[] }>();
  for (const a of albums) {
    for (const key of keys(a)) {
      const g = map.get(key) ?? { count: 0, scores: [] };
      g.count++;
      if (a.score !== null) g.scores.push(a.score);
      map.set(key, g);
    }
  }
  return [...map].map(([key, g]) => ({ key, count: g.count, scored: g.scores.length, avg: mean(g.scores) }));
}

export type Fact = { label: string; value: string; sub?: string; href?: string; wide?: boolean };

export function computeStats(lib: Library, albums: Album[]) {
  const tracks = lib.tracks;
  const rated = tracks.filter((t): t is Track & { rating: number } => t.rating !== null);
  const scored = albums.filter((a) => a.score !== null);
  const ratings = rated.map((t) => t.rating);

  // Rating distribution, one column per value of the scale.
  const values = scaleValues(lib.scale.min, lib.scale.max, lib.scale.step);
  const dist = values.map((v) => ({ value: v, count: 0 }));
  for (const r of ratings) {
    const i = values.findIndex((v) => Math.abs(v - r) < lib.scale.step / 2);
    if (i >= 0) dist[i].count++;
  }

  const artists = groupBy(albums, (a) => [a.artist]);
  const minAlbums = artists.filter((g) => g.scored >= 2).length >= 5 ? 2 : 1;
  const topArtists = artists
    .filter((g) => g.avg !== null && g.scored >= minAlbums)
    .sort((a, b) => b.avg! - a.avg! || b.scored - a.scored);
  const mostAlbums = [...artists].sort((a, b) => b.count - a.count || (b.avg ?? 0) - (a.avg ?? 0));

  const genres = groupBy(albums, (a) => a.genres);
  const genresByCount = [...genres].sort((a, b) => b.count - a.count).slice(0, 12);
  const genresByAvg = genres
    .filter((g) => g.avg !== null && g.scored >= 3)
    .sort((a, b) => b.avg! - a.avg!)
    .slice(0, 12);

  const decades = groupBy(albums.filter((a) => a.decade), (a) => [a.decade]).sort((a, b) => a.key.localeCompare(b.key));

  const yearGroups = groupBy(albums.filter((a) => a.year), (a) => [String(a.year)]);
  const years: Group[] = [];
  if (yearGroups.length) {
    const byYear = new Map(yearGroups.map((g) => [Number(g.key), g]));
    const ys = [...byYear.keys()];
    for (let y = Math.min(...ys); y <= Math.max(...ys); y++) {
      years.push(byYear.get(y) ?? { key: String(y), count: 0, scored: 0, avg: null });
    }
  }

  // Whole rankings: the page shows the first 10 and expands on request.
  const bestAlbums = [...scored].sort((a, b) => b.score! - a.score! || b.rated - a.rated);

  return {
    totals: {
      tracks: tracks.length,
      rated: rated.length,
      albums: albums.length,
      scored: scored.length,
      complete: albums.filter(isComplete).length,
      avgTrack: mean(ratings),
      avgAlbum: mean(scored.map((a) => a.score!)),
      ratedSeconds: rated.reduce((s, t) => s + t.duration, 0),
    },
    dist,
    topArtists,
    topArtistsMin: minAlbums,
    mostAlbums,
    genresByCount,
    genresByAvg,
    decades,
    years,
    bestAlbums,
    facts: facts(lib, albums, rated, yearGroups),
  };
}

function facts(lib: Library, albums: Album[], rated: (Track & { rating: number })[], years: Group[]): Fact[] {
  const out: Fact[] = [];
  const fmt = (n: number) => n.toLocaleString("pt-BR", { maximumFractionDigits: 2 });
  const fmt1 = (n: number) => n.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 2 });
  const link = (a: Album) => `/album/${a.id}`;

  if (rated.length) {
    const counts = new Map<number, number>();
    for (const t of rated) counts.set(t.rating, (counts.get(t.rating) ?? 0) + 1);
    const [mode, modeCount] = [...counts].sort((a, b) => b[1] - a[1])[0];
    out.push({
      label: "Nota que você mais dá",
      value: fmt(mode),
      sub: `${modeCount.toLocaleString("pt-BR")} músicas (${Math.round((modeCount / rated.length) * 100)}%)`,
    });

    const max = lib.scale.max;
    const perfect = rated.filter((t) => t.rating === max);
    const perfectByAlbum = new Map<string, number>();
    for (const t of perfect) perfectByAlbum.set(`${t.artist}\u0000${t.album}`, (perfectByAlbum.get(`${t.artist}\u0000${t.album}`) ?? 0) + 1);
    const top = [...perfectByAlbum].sort((a, b) => b[1] - a[1])[0];
    const topAlbum = top && albums.find((a) => `${a.artist}\u0000${a.name}` === top[0]);
    out.push({
      label: `Notas ${fmt(max)}`,
      value: perfect.length.toLocaleString("pt-BR"),
      sub: topAlbum ? `mais em ${topAlbum.name} (${top[1]})` : "nenhuma ainda",
      href: topAlbum ? link(topAlbum) : undefined,
    });
  }

  // Spread of the track ratings inside an album.
  const spread = albums
    .filter((a) => isComplete(a) && a.total >= 6)
    .map((a) => ({ a, sd: stdev(a.tracks.map((t) => t.rating as number)) }));
  if (spread.length >= 2) {
    spread.sort((x, y) => x.sd - y.sd);
    const steady = spread[0];
    const uneven = spread[spread.length - 1];
    out.push({
      label: "Disco mais constante",
      value: steady.a.name,
      sub: `${steady.a.artist} · todas perto de ${fmt1(mean(steady.a.tracks.map((t) => t.rating as number))!)}`,
      href: link(steady.a),
    });
    const rs = uneven.a.tracks.map((t) => t.rating as number);
    out.push({
      label: "Disco mais irregular",
      value: uneven.a.name,
      sub: `${uneven.a.artist} · de ${fmt(Math.min(...rs))} a ${fmt(Math.max(...rs))}`,
      href: link(uneven.a),
    });
  }

  const bestYear = years.filter((g) => g.scored >= 3 && g.avg !== null).sort((a, b) => b.avg! - a.avg!)[0];
  if (bestYear) {
    out.push({
      label: "Melhor ano",
      value: bestYear.key,
      sub: `média ${fmt1(bestYear.avg!)} em ${bestYear.scored} álbuns`,
      href: `/albuns?q=${bestYear.key}&ordem=nota`,
    });
  }

  const byArtist = new Map<string, number>();
  for (const t of rated) byArtist.set(t.artist, (byArtist.get(t.artist) ?? 0) + 1);
  const busiest = [...byArtist].sort((a, b) => b[1] - a[1])[0];
  if (busiest) {
    out.push({
      label: "Artista com mais notas",
      value: busiest[0],
      sub: `${busiest[1].toLocaleString("pt-BR")} músicas avaliadas`,
      href: `/albuns?q=${encodeURIComponent(busiest[0])}&ordem=ano`,
    });
  }

  const longest = [...albums]
    .map((a) => ({ a, s: a.tracks.reduce((s, t) => s + t.duration, 0) }))
    .sort((x, y) => y.s - x.s)[0];
  if (longest && longest.s > 0) {
    out.push({
      label: "Disco mais longo",
      value: longest.a.name,
      sub: `${longest.a.artist} · ${Math.round(longest.s / 60)} min`,
      href: link(longest.a),
    });
  }

  const best = rated.filter((t) => t.rating === lib.scale.max && t.duration > 0).sort((a, b) => b.duration - a.duration)[0];
  if (best) {
    const a = albums.find((x) => x.artist === best.artist && x.name === best.album);
    out.push({
      label: `Maior música com nota ${fmt(lib.scale.max)}`,
      value: best.name,
      sub: `${best.artist} · ${Math.floor(best.duration / 60)}:${String(best.duration % 60).padStart(2, "0")}`,
      href: a ? link(a) : undefined,
      wide: true,
    });
  }

  return out;
}
