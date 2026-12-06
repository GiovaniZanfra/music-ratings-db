"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { useLibrary } from "@/components/library";
import { AlbumItem, Icon, LoadState } from "@/components/ui";
import { byAdded, byNearlyComplete, byRecency, fmtInt, fold, isComplete } from "@/lib/albums";
import type { Album } from "@/lib/types";

const FILTERS = [
  { id: "todos", label: "Todos", test: () => true },
  { id: "faltando", label: "Faltando", test: (a: Album) => !isComplete(a) },
  { id: "completos", label: "Completos", test: isComplete },
] as const;

const SORTS = {
  recentes: "Recentes",
  adicionados: "Adicionados",
  quase: "Quase completos",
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

  const list = useMemo(() => {
    const words = fold(query).split(" ").filter(Boolean);
    const out = albums.filter((a) => {
      if (!filter.test(a)) return false;
      if (!words.length) return true;
      const hay = fold(`${a.name} ${a.artist} ${a.genres.join(" ")} ${a.year ?? ""} ${a.decade}`);
      return words.every((w) => hay.includes(w));
    });
    const cmp: Record<Sort, (a: Album, b: Album) => number> = {
      recentes: byRecency(ratedAt),
      adicionados: byAdded,
      quase: byNearlyComplete(ratedAt),
      nota: (a, b) => (b.score ?? -1) - (a.score ?? -1) || b.rated / b.total - a.rated / a.total,
      ano: (a, b) => (b.year ?? 0) - (a.year ?? 0) || collator.compare(a.artist, b.artist),
      album: (a, b) => collator.compare(a.name, b.name),
      artista: (a, b) => collator.compare(a.artist, b.artist) || (a.year ?? 0) - (b.year ?? 0),
    };
    return out.sort(cmp[sort]);
  }, [albums, query, filter, sort, ratedAt]);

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
            placeholder="Álbum, artista, gênero, ano…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Buscar álbuns"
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
              <AlbumItem key={a.id} album={a} />
            ))}
          </div>
        ) : (
          <div className="list empty">Nenhum álbum encontrado.</div>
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
