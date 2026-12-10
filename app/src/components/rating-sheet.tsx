"use client";

import { useEffect, useRef, useState } from "react";
import { fmtDuration, fmtRating, scaleValues } from "@/lib/albums";
import type { Album } from "@/lib/types";
import { useLibrary } from "./library";

/**
 * Bottom sheet to rate an album's tracks one after another: picking a
 * rating saves it and jumps to the next track still without one.
 */
export function RatingSheet({ album, start, onClose }: { album: Album; start: number; onClose: () => void }) {
  const { lib, rate } = useLibrary();
  const [index, setIndex] = useState(start);
  const [flash, setFlash] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const scale = lib?.scale ?? { min: 0, max: 5, step: 0.25 };
  const values = scaleValues(scale.min, scale.max, scale.step);
  const track = album.tracks[index];

  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
      if (timer.current) clearTimeout(timer.current);
    };
  }, [onClose]);

  if (!track) return null;

  const nextUnrated = (from: number) => {
    const n = album.tracks.length;
    for (let k = 1; k < n; k++) {
      const i = (from + k) % n;
      if (album.tracks[i].rating === null) return i;
    }
    return null;
  };

  const pick = (value: number) => {
    if (timer.current) return; // already moving on
    if (value !== track.rating) rate(track, album.id, value);
    setFlash(value);
    timer.current = setTimeout(() => {
      timer.current = null;
      setFlash(null);
      const next = nextUnrated(index);
      if (next === null) onClose();
      else setIndex(next);
    }, 220);
  };

  const current = flash ?? track.rating;
  const left = album.tracks.filter((t) => t.rating === null).length;

  return (
    <>
      <div className="sheet-backdrop" onClick={onClose} />
      <div className="sheet" role="dialog" aria-modal="true" aria-label={`Nota para ${track.name}`}>
        <div className="grabber" />
        <div className="sheet-top">
          <span>
            Música {index + 1} de {album.tracks.length}
            {left > 0 ? ` · faltam ${left}` : " · todas com nota"}
          </span>
          <button className="text-btn" onClick={onClose}>
            Fechar
          </button>
        </div>
        <div className="sheet-title">{track.name}</div>
        <div className="sheet-sub">
          {[fmtDuration(track.duration), track.rating !== null ? `nota atual ${fmtRating(track.rating)}` : "sem nota"]
            .filter(Boolean)
            .join(" · ")}
        </div>

        <div className={`rating-grid${values.length > 11 ? " halves" : ""}`}>
          {values.map((v) => (
            <button key={v} aria-pressed={current === v} onClick={() => pick(v)}>
              {fmtRating(v)}
            </button>
          ))}
        </div>

        <div className="sheet-actions">
          <button onClick={() => setIndex(index - 1)} disabled={index === 0}>
            ‹ Anterior
          </button>
          <button onClick={() => rate(track, album.id, null)} disabled={track.rating === null}>
            Limpar
          </button>
          <button onClick={() => setIndex(index + 1)} disabled={index === album.tracks.length - 1}>
            Próxima ›
          </button>
        </div>
      </div>
    </>
  );
}
