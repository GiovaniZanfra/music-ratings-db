"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useLibrary } from "@/components/library";
import { RatingSheet } from "@/components/rating-sheet";
import { Icon, LoadState, Progress } from "@/components/ui";
import { fmtDuration, fmtLength, fmtRating, fmtScore, isComplete } from "@/lib/albums";

export default function AlbumPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { byId, status, saving } = useLibrary();
  const album = byId.get(id);
  const [sheetAt, setSheetAt] = useState<number | null>(null);
  const close = useCallback(() => setSheetAt(null), []);

  // Opened from a song search (?faixa=<sheet row>): show that song, marked until a rating sheet opens.
  const faixa = Number(useSearchParams().get("faixa")) || null;
  const [marked, setMarked] = useState(faixa);
  const open = (i: number) => {
    setMarked(null);
    setSheetAt(i);
  };
  const hasAlbum = !!album; // not `album`: it changes after each rating, and the page must not jump back
  useEffect(() => {
    if (hasAlbum && faixa) document.getElementById(`faixa-${faixa}`)?.scrollIntoView({ block: "center" });
  }, [hasAlbum, faixa]);

  const goBack = () => {
    if (window.history.length > 1) router.back();
    else router.push("/albuns");
  };

  return (
    <main className="page">
      <button className="back" onClick={goBack}>
        <Icon.back />
        Voltar
      </button>

      <LoadState>
        {!album ? (
          <div className="card empty">
            {status === "loading" ? "Carregando…" : "Esse álbum não está na planilha."}
          </div>
        ) : (
          <>
            <div className="album-head">
              <h1>{album.name}</h1>
              <Link className="album-artist" href={`/albuns?q=${encodeURIComponent(album.artist)}&ordem=ano`}>
                {album.artist}
              </Link>
              <div className="chips">
                {album.year && <span className="chip">{album.year}</span>}
                {album.genres.map((g) => (
                  <Link key={g} className="chip" href={`/albuns?q=${encodeURIComponent(g)}`}>
                    {g}
                  </Link>
                ))}
                <span className="chip">
                  {album.total} músicas · {fmtLength(album.tracks.reduce((s, t) => s + t.duration, 0))}
                </span>
              </div>
            </div>

            <section className="card" style={{ marginTop: 18 }}>
              <div className="score-card" style={{ marginTop: 0 }}>
                <div className={`score-big${album.score === null ? " empty-score" : ""}`}>{fmtScore(album.score)}</div>
                <div className="score-meta">
                  {album.final !== null && album.raw !== null && album.raw !== album.final ? (
                    <>
                      Nota final · bruta <strong>{fmtScore(album.raw)}</strong>
                      <br />
                    </>
                  ) : (
                    <>
                      Nota do álbum
                      <br />
                    </>
                  )}
                  Média das músicas <strong>{fmtScore(album.trackAvg)}</strong>
                  {saving > 0 && <div className="updating">recalculando na planilha…</div>}
                </div>
              </div>

              <div style={{ marginTop: 16 }}>
                <div className="progress-row">
                  <span>
                    <strong>{album.rated}</strong> de {album.total} músicas com nota
                  </span>
                  {isComplete(album) ? (
                    <span className="done-label">
                      <Icon.check /> completo
                    </span>
                  ) : (
                    <span>
                      faltam <strong>{album.total - album.rated}</strong>
                    </span>
                  )}
                </div>
                <Progress rated={album.rated} total={album.total} />
              </div>

              {!isComplete(album) && (
                <button
                  className="primary-btn"
                  onClick={() => open(Math.max(0, album.tracks.findIndex((t) => t.rating === null)))}
                >
                  {album.rated === 0 ? "Começar a avaliar" : "Avaliar as que faltam"}
                </button>
              )}

              {album.notes && <div className="notes">{album.notes}</div>}
            </section>

            <section className="section">
              <div className="list">
                {album.tracks.map((t, i) => (
                  <button
                    key={`${t.row}-${t.name}`}
                    id={`faixa-${t.row}`}
                    className={`track${t.row === marked ? " found" : ""}`}
                    onClick={() => open(i)}
                  >
                    <span className="track-n">{i + 1}</span>
                    <span className="track-main">
                      <span className="track-name" style={{ display: "block" }}>
                        {t.name}
                      </span>
                      {(t.duration > 0 || t.notes) && (
                        <span className="track-sub" style={{ display: "block" }}>
                          {[fmtDuration(t.duration), t.notes].filter(Boolean).join(" · ")}
                        </span>
                      )}
                    </span>
                    <span className={`pill${t.rating === null ? " none" : ""}`}>
                      {t.rating === null ? "nota" : fmtRating(t.rating)}
                    </span>
                  </button>
                ))}
              </div>
            </section>

            {sheetAt !== null && <RatingSheet album={album} start={sheetAt} onClose={close} />}
          </>
        )}
      </LoadState>
    </main>
  );
}
