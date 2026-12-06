"use client";

import Link from "next/link";
import { useMemo } from "react";
import { useLibrary } from "@/components/library";
import { AlbumList, LoadState, Progress, RefreshButton, SyncLine } from "@/components/ui";
import { byAdded, byNearlyComplete, byRecency, fmtInt, fmtPct, fmtScore, isComplete } from "@/lib/albums";

export default function Home() {
  const { albums, lib, ratedAt } = useLibrary();

  const view = useMemo(() => {
    const tracks = lib?.tracks ?? [];
    const rated = tracks.filter((t) => t.rating !== null);
    const sorted = [...albums].sort(byRecency(ratedAt));
    return {
      total: tracks.length,
      rated: rated.length,
      avg: rated.length ? rated.reduce((s, t) => s + (t.rating as number), 0) / rated.length : null,
      complete: albums.filter(isComplete).length,
      // Started (or listened to) but not finished, closest to done first.
      toRate: albums
        .filter((a) => !isComplete(a) && (a.rated > 0 || a.lastPlayed !== null))
        .sort(byNearlyComplete(ratedAt))
        .slice(0, 6),
      added: [...albums].sort(byAdded).slice(0, 6),
      latest: sorted.filter((a) => isComplete(a) && a.score !== null).slice(0, 8),
    };
  }, [albums, lib, ratedAt]);

  return (
    <main className="page">
      <header className="page-header">
        <div>
          <h1 className="page-title">Notas</h1>
          <div className="page-sub">
            <SyncLine />
          </div>
        </div>
        <RefreshButton />
      </header>

      <LoadState>
        <section className="card">
          <div className="hero-figure">{fmtPct(view.total ? view.rated / view.total : 0)}</div>
          <div className="hero-label">
            {fmtInt(view.rated)} de {fmtInt(view.total)} músicas com nota
          </div>
          <div style={{ marginTop: 12 }}>
            <Progress rated={view.rated} total={view.total} />
          </div>
          <div className="tiles">
            <div className="tile">
              <div className="tile-value">{fmtInt(albums.length)}</div>
              <div className="tile-label">álbuns</div>
            </div>
            <div className="tile">
              <div className="tile-value">{fmtInt(view.complete)}</div>
              <div className="tile-label">completos</div>
            </div>
            <div className="tile">
              <div className="tile-value">{fmtScore(view.avg)}</div>
              <div className="tile-label">média das músicas</div>
            </div>
          </div>
        </section>

        <section className="section">
          <div className="section-head">
            <h2 className="section-title">Continuar avaliando</h2>
            <Link className="section-link" href="/albuns?filtro=faltando&ordem=quase">
              Ver todos
            </Link>
          </div>
          <AlbumList albums={view.toRate} empty="Nenhum álbum pela metade. 🎉" />
        </section>

        <section className="section">
          <div className="section-head">
            <h2 className="section-title">Adicionados recentemente</h2>
            <Link className="section-link" href="/albuns?ordem=adicionados">
              Ver todos
            </Link>
          </div>
          <AlbumList albums={view.added} empty="Nenhum álbum na planilha ainda." />
        </section>

        <section className="section">
          <div className="section-head">
            <h2 className="section-title">Últimos com nota</h2>
            <Link className="section-link" href="/albuns?filtro=completos">
              Ver todos
            </Link>
          </div>
          <AlbumList albums={view.latest} empty="Nenhum álbum com todas as músicas avaliadas ainda." />
        </section>
      </LoadState>
    </main>
  );
}
