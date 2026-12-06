"use client";

import Link from "next/link";
import { fmtAgo, fmtRating, fmtScore, isComplete } from "@/lib/albums";
import type { Album, Track } from "@/lib/types";
import { useLibrary } from "./library";

const svg = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;

export const Icon = {
  home: () => (
    <svg viewBox="0 0 24 24" {...svg} aria-hidden>
      <path d="M3 10.5 12 3l9 7.5" />
      <path d="M5 9.5V20h5v-6h4v6h5V9.5" />
    </svg>
  ),
  albums: () => (
    <svg viewBox="0 0 24 24" {...svg} aria-hidden>
      <circle cx="12" cy="12" r="9" />
      <circle cx="12" cy="12" r="2.5" />
    </svg>
  ),
  stats: () => (
    <svg viewBox="0 0 24 24" {...svg} aria-hidden>
      <path d="M5 20V11M12 20V4M19 20v-6" />
    </svg>
  ),
  refresh: () => (
    <svg viewBox="0 0 24 24" {...svg} aria-hidden>
      <path d="M20 12a8 8 0 1 1-2.34-5.66L20 8.5" />
      <path d="M20 3.5v5h-5" />
    </svg>
  ),
  back: () => (
    <svg viewBox="0 0 24 24" {...svg} strokeWidth={2.4} aria-hidden>
      <path d="m15 5-7 7 7 7" />
    </svg>
  ),
  search: () => (
    <svg viewBox="0 0 24 24" {...svg} aria-hidden>
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.5-3.5" />
    </svg>
  ),
  note: () => (
    <svg viewBox="0 0 24 24" {...svg} aria-hidden>
      <path d="M9 18V5l11-2v13" />
      <circle cx="6" cy="18" r="3" />
      <circle cx="17" cy="16" r="3" />
    </svg>
  ),
  check: () => (
    <svg viewBox="0 0 24 24" {...svg} strokeWidth={3} aria-hidden>
      <path d="m5 12.5 4.5 4.5L19 7.5" />
    </svg>
  ),
};

export function Progress({ rated, total, thin }: { rated: number; total: number; thin?: boolean }) {
  const pct = total ? (rated / total) * 100 : 0;
  return (
    <div
      className={`progress${thin ? " thin" : ""}${rated === total && total > 0 ? " done" : ""}`}
      role="meter"
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={rated}
      aria-label={`${rated} de ${total} músicas com nota`}
    >
      <span style={{ width: `${pct}%` }} />
    </div>
  );
}

/** A song a search found in an album, and how many other songs it found there. */
export type SongHit = { track: Track; more: number };

export function AlbumItem({ album, hit }: { album: Album; hit?: SongHit }) {
  const complete = isComplete(album);
  const sub = [album.artist, album.year].filter(Boolean).join(" · ");
  return (
    <Link href={`/album/${album.id}${hit ? `?faixa=${hit.track.row}` : ""}`} className="album-item">
      <div className={`badge${album.score !== null ? " has" : ""}`} aria-label="Nota do álbum">
        {fmtScore(album.score)}
      </div>
      <div className="album-main">
        <div className="album-title">{album.name}</div>
        <div className="album-sub">{sub}</div>
        {hit && (
          <div className="album-songs">
            <Icon.note />
            <span className="sr-only">Música encontrada: </span>
            <span className="song-name">{hit.track.name}</span>
            <span className="song-meta">· {hit.track.rating === null ? "sem nota" : fmtRating(hit.track.rating)}</span>
            {hit.more > 0 && (
              <span className="song-meta">
                +{hit.more}
                <span className="sr-only"> {hit.more === 1 ? "outra" : "outras"}</span>
              </span>
            )}
          </div>
        )}
        <Progress rated={album.rated} total={album.total} thin />
      </div>
      <div className="album-count">
        {complete ? (
          <span className="done-label" aria-label="Todas as músicas com nota">
            <Icon.check />
          </span>
        ) : (
          `${album.rated}/${album.total}`
        )}
      </div>
    </Link>
  );
}

export function AlbumList({ albums, empty }: { albums: Album[]; empty?: string }) {
  if (!albums.length) return <div className="list empty">{empty ?? "Nada por aqui."}</div>;
  return (
    <div className="list">
      {albums.map((a) => (
        <AlbumItem key={a.id} album={a} />
      ))}
    </div>
  );
}

export function RefreshButton() {
  const { refresh, refreshing } = useLibrary();
  return (
    <button
      className={`icon-btn${refreshing ? " spin" : ""}`}
      onClick={() => refresh()}
      aria-label="Atualizar da planilha"
      disabled={refreshing}
    >
      <Icon.refresh />
    </button>
  );
}

/** "Atualizado há 3 min", plus whether ratings are still being saved. */
export function SyncLine() {
  const { lib, saving, refreshing } = useLibrary();
  if (saving > 0)
    return (
      <span>
        <span className="saving-dot" />
        Salvando na planilha…
      </span>
    );
  if (refreshing && !lib) return <span>Lendo a planilha…</span>;
  return <span>{lib ? `Atualizado ${fmtAgo(lib.fetchedAt)}` : ""}</span>;
}

/** Offline / error notice, and the first-load skeleton. */
export function LoadState({ children }: { children: React.ReactNode }) {
  const { status, error, lib } = useLibrary();
  if (status === "loading" && !lib) {
    return (
      <>
        <div className="skeleton" style={{ height: 150 }} />
        <div className="skeleton" />
        <div className="skeleton" />
        <div className="skeleton" />
      </>
    );
  }
  if (status === "error" && !lib) {
    return (
      <div className="card empty">
        Não consegui ler a planilha.
        <br />
        <span style={{ fontSize: 13 }}>{error}</span>
      </div>
    );
  }
  return (
    <>
      {error && (
        <div className="banner">
          <strong>Sem conexão com a planilha.</strong> Mostrando a última cópia salva no celular.
        </div>
      )}
      {children}
    </>
  );
}

export function Toast() {
  const { toast } = useLibrary();
  if (!toast) return null;
  return (
    <div className="toast" role="status">
      {toast}
    </div>
  );
}
