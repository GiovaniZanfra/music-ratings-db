"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { useLibrary } from "@/components/library";
import { AlbumItem, Icon, LoadState, type SongHit } from "@/components/ui";
import { byRecency, fmtInt, fold, foldCached, isComplete } from "@/lib/albums";
import type { Album, Track } from "@/lib/types";

const FILTERS = [
  { id: "todos", label: "Todos", test: () => true },
  { id: "faltando", label: "Faltando", test: (a: Album) => !isComplete(a) },
  { id: "completos", label: "Completos", test: isComplete },
] as const;

const SORTS = {
  recentes: "Recentes",
  nota: "Maior nota",
  ano: "Ano",
  album: "Álbum (A–Z)",
  artista: "Artista (A–Z)",
} as const;
type Sort = keyof typeof SORTS;

const PAGE = 60;
const collator = new Intl.Collator("pt-BR", { sensitivity: "base" });

function Albums() {
  const { albums, ratedAt } = useLibrary();
  const params = useSearchParams();
  const router = useRouter();

  const [query, setQuery] = useState(params.get("q") ?? "");
  const filter = FILTERS.find((f) => f.id === params.get("filtro")) ?? FILTERS[0];
  const sort: Sort = (params.get("ordem") as Sort) in SORTS ? (params.get("ordem") as Sort) : "recentes";
  const [shown, setShown] = useState(PAGE);
  const more = useRef<HTMLDivElement>(null);

  // Filter and sort live in the URL, so "back" from an album keeps them.
  const setParam = (key: string, value: string | null) => {
    const next = new URLSearchParams(params.toString());
    if (value) next.set(key, value);
    else next.delete(key);
    if (next.toString() === params.toString()) return;
    router.replace(`/albuns${next.size ? `?${next}` : ""}`, { scroll: false });
  };

  useEffect(() => {
    const t = setTimeout(() => setParam("q", query.trim() || null), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query]);

  const index = useMemo(
    () =>
      albums.map((a) => ({
        album: a,
        hay: foldCached(`${a.name} ${a.artist} ${a.genres.join(" ")} ${a.year ?? ""} ${a.decade}`),
        tracks: a.tracks.map((t) => foldCached(t.name)),
      })),
    [albums],
  );

  // Albums that match the query, and for those found through a song, the best song.
  const { list, hits } = useMemo(() => {
    const q = fold(query);
    const words = q.split(" ").filter(Boolean);
    const hits = new Map<string, SongHit>();
    const out: Album[] = [];
    for (const { album: a, hay, tracks } of index) {
      if (!filter.test(a)) continue;
      if (words.every((w) => hay.includes(w))) {
        out.push(a);
        continue;
      }
      if (q.length < 2) continue; // one letter is in some song of nearly every album
      // Words can mix album and song ("radiohead creep"). Same-named songs (live, remaster) count once.
      const found = new Map<string, Track>();
      tracks.forEach((name, i) => {
        if (!found.has(name) && words.every((w) => hay.includes(w) || name.includes(w))) found.set(name, a.tracks[i]);
      });
      if (!found.size) continue;
      // Show the song the query names best: exact title, then title start, then album order.
      const song = words.filter((w) => !hay.includes(w)).join(" ");
      const rank = (name: string) => (name === song ? 0 : name.startsWith(song) ? 1 : 2);
      const [, track] = [...found].reduce((best, cur) => (rank(cur[0]) < rank(best[0]) ? cur : best));
      out.push(a);
      hits.set(a.id, { track, more: found.size - 1 });
    }
    const cmp: Record<Sort, (a: Album, b: Album) => number> = {
      recentes: byRecency(ratedAt),
      nota: (a, b) => (b.score ?? -1) - (a.score ?? -1) || b.rated / b.total - a.rated / a.total,
      ano: (a, b) => (b.year ?? 0) - (a.year ?? 0) || collator.compare(a.artist, b.artist),
      album: (a, b) => collator.compare(a.name, b.name),
      artista: (a, b) => collator.compare(a.artist, b.artist) || (a.year ?? 0) - (b.year ?? 0),
    };
    return { list: out.sort(cmp[sort]), hits };
  }, [index, query, filter, sort, ratedAt]);

  useEffect(() => setShown(PAGE), [query, filter, sort]);

  // Render the list in pages as you scroll: a few thousand rows at once is slow on a phone.
  useEffect(() => {
    const el = more.current;
    if (!el) return;
    const io = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting) setShown((n) => n + PAGE);
    }, { rootMargin: "600px" });
    io.observe(el);
    return () => io.disconnect();
  }, [list, shown]);

  return (
    <>
      <div className="sticky-tools">
        <div className="search">
          <Icon.search />
          <input
            type="search"
            inputMode="search"
            placeholder="Álbum, artista, música, gênero, ano…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Buscar álbuns e músicas"
            enterKeyHint="search"
          />
          {query && (
            <button className="clear-btn" onClick={() => setQuery("")} aria-label="Limpar busca">
              ✕
            </button>
          )}
        </div>
        <div className="controls">
          <div className="segmented" role="group" aria-label="Filtro">
            {FILTERS.map((f) => (
              <button
                key={f.id}
                aria-pressed={f.id === filter.id}
                onClick={() => setParam("filtro", f.id === "todos" ? null : f.id)}
              >
                {f.label}
              </button>
            ))}
          </div>
          <select
            className="select"
            value={sort}
            onChange={(e) => setParam("ordem", e.target.value === "recentes" ? null : e.target.value)}
            aria-label="Ordenar"
          >
            {Object.entries(SORTS).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <LoadState>
        <div className="result-count">
          {fmtInt(list.length)} {list.length === 1 ? "álbum" : "álbuns"}
        </div>
        {list.length ? (
          <div className="list">
            {list.slice(0, shown).map((a) => (
              <AlbumItem key={a.id} album={a} hit={hits.get(a.id)} />
            ))}
          </div>
        ) : (
          <div className="list empty">Nenhum álbum ou música encontrado.</div>
        )}
        {shown < list.length && <div ref={more} style={{ height: 1 }} />}
      </LoadState>
    </>
  );
}

export default function AlbumsPage() {
  return (
    <main className="page" style={{ paddingTop: 0 }}>
      <Suspense>
        <Albums />
      </Suspense>
    </main>
  );
}
