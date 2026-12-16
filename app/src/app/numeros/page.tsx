"use client";

import Link from "next/link";
import { useMemo, useRef, useState } from "react";
import { Bars, Columns } from "@/components/charts";
import { useLibrary } from "@/components/library";
import { LoadState, RefreshButton } from "@/components/ui";
import { fmtHours, fmtInt, fmtPct, fmtRating, fmtScore } from "@/lib/albums";
import { computeStats, type Group } from "@/lib/stats";

function Toggle<T extends string>({ value, options, onChange }: { value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <div className="segmented" role="group" style={{ marginBottom: 14 }}>
      {options.map(([id, label]) => (
        <button key={id} aria-pressed={id === value} onClick={() => onChange(id)}>
          {label}
        </button>
      ))}
    </div>
  );
}

const plural = (n: number, one: string, many: string) => `${fmtInt(n)} ${n === 1 ? one : many}`;

// Rankings open on their top 10 and grow on request.
const TOP = 10;
const STEP = 20;

function More({
  shown,
  total,
  onChange,
  section,
}: {
  shown: number;
  total: number;
  onChange: (n: number) => void;
  section: React.RefObject<HTMLElement | null>;
}) {
  if (total <= TOP) return null;
  const less = () => {
    onChange(TOP);
    // Folding a long list would leave you far below it: go back to its title.
    const el = section.current;
    if (el && el.getBoundingClientRect().top < 0) el.scrollIntoView({ block: "start" });
  };
  return (
    <div className="more-row">
      {shown < total && (
        <button className="text-btn" onClick={() => onChange(Math.min(total, shown + STEP))}>
          Ver mais {Math.min(STEP, total - shown)}
        </button>
      )}
      {shown > TOP && (
        <button className="text-btn" onClick={less}>
          Ver menos
        </button>
      )}
      <span className="more-count">
        {fmtInt(Math.min(shown, total))} de {fmtInt(total)}
      </span>
    </div>
  );
}

export default function StatsPage() {
  const { lib, albums } = useLibrary();
  const stats = useMemo(() => (lib ? computeStats(lib, albums) : null), [lib, albums]);
  const [artistMode, setArtistMode] = useState<"nota" | "qtd">("nota");
  const [genreMode, setGenreMode] = useState<"qtd" | "nota">("qtd");
  const [decadeMode, setDecadeMode] = useState<"qtd" | "nota">("qtd");
  const [artistsShown, setArtistsShown] = useState(TOP);
  const [albumsShown, setAlbumsShown] = useState(TOP);
  const artistsRef = useRef<HTMLElement>(null);
  const albumsRef = useRef<HTMLElement>(null);
  const max = lib?.scale.max ?? 5;

  const groupBars = (groups: Group[], mode: "qtd" | "nota", href: (g: Group) => string) =>
    groups.map((g) =>
      mode === "nota"
        ? { label: g.key, sub: plural(g.scored, "álbum com nota", "álbuns com nota"), value: g.avg ?? 0, display: fmtScore(g.avg), href: href(g) }
        : { label: g.key, sub: g.avg !== null ? `média ${fmtScore(g.avg)}` : "sem nota", value: g.count, display: fmtInt(g.count), href: href(g) },
    );

  return (
    <main className="page">
      <header className="page-header">
        <div>
          <h1 className="page-title">Números</h1>
          <div className="page-sub">O que a planilha diz sobre o seu gosto</div>
        </div>
        <RefreshButton />
      </header>

      <LoadState>
        {stats && (
          <>
            <section className="card">
              <div className="hero-figure">{fmtScore(stats.totals.avgAlbum)}</div>
              <div className="hero-label">nota média dos {fmtInt(stats.totals.scored)} álbuns com nota</div>
              <div className="tiles">
                <div className="tile">
                  <div className="tile-value">{fmtScore(stats.totals.avgTrack)}</div>
                  <div className="tile-label">média das músicas</div>
                </div>
                <div className="tile">
                  <div className="tile-value">{fmtPct(stats.totals.tracks ? stats.totals.rated / stats.totals.tracks : 0)}</div>
                  <div className="tile-label">músicas com nota</div>
                </div>
                <div className="tile">
                  <div className="tile-value">{fmtHours(stats.totals.ratedSeconds)}</div>
                  <div className="tile-label">de música avaliada</div>
                </div>
              </div>
            </section>

            <section className="section">
              <div className="section-head">
                <h2 className="section-title">Suas notas</h2>
              </div>
              <div className="card">
                <Columns
                  data={stats.dist.map((d) => ({
                    label: fmtRating(d.value),
                    value: d.count,
                    readout: plural(d.count, "música", "músicas"),
                    detail: `com nota ${fmtRating(d.value)} · ${fmtPct(stats.totals.rated ? d.count / stats.totals.rated : 0)}`,
                  }))}
                  labelEvery={stats.dist.length > 12 ? 2 : 1}
                  caption="Quantas músicas receberam cada nota. Toque numa coluna para ver o número."
                />
              </div>
            </section>

            {stats.facts.length > 0 && (
              <section className="section">
                <div className="section-head">
                  <h2 className="section-title">Curiosidades</h2>
                </div>
                <div className="facts">
                  {stats.facts.map((f) => {
                    const body = (
                      <>
                        <div className="fact-label">{f.label}</div>
                        <div className="fact-value">{f.value}</div>
                        {f.sub && <div className="fact-sub">{f.sub}</div>}
                      </>
                    );
                    const cls = `fact${f.wide ? " wide" : ""}`;
                    return f.href ? (
                      <Link key={f.label} href={f.href} className={cls}>
                        {body}
                      </Link>
                    ) : (
                      <div key={f.label} className={cls}>
                        {body}
                      </div>
                    );
                  })}
                </div>
              </section>
            )}

            <section className="section" ref={artistsRef}>
              <div className="section-head">
                <h2 className="section-title">Top artistas</h2>
              </div>
              <div className="card">
                <Toggle
                  value={artistMode}
                  onChange={(m) => {
                    setArtistMode(m);
                    setArtistsShown(TOP);
                  }}
                  options={[
                    ["nota", "Maior média"],
                    ["qtd", "Mais álbuns"],
                  ]}
                />
                {artistMode === "nota" ? (
                  <Bars
                    domain={[0, max]}
                    data={stats.topArtists.slice(0, artistsShown).map((g) => ({
                      label: g.key,
                      sub: plural(g.scored, "álbum com nota", "álbuns com nota"),
                      value: g.avg!,
                      display: fmtScore(g.avg),
                      href: `/albuns?q=${encodeURIComponent(g.key)}&ordem=ano`,
                    }))}
                  />
                ) : (
                  <Bars
                    data={groupBars(stats.mostAlbums.slice(0, artistsShown), "qtd", (g) => `/albuns?q=${encodeURIComponent(g.key)}&ordem=ano`)}
                  />
                )}
                <More
                  shown={artistsShown}
                  total={(artistMode === "nota" ? stats.topArtists : stats.mostAlbums).length}
                  onChange={setArtistsShown}
                  section={artistsRef}
                />
                {artistMode === "nota" && stats.topArtistsMin > 1 && (
                  <div className="chart-note">Média das notas dos álbuns, só artistas com 2 ou mais álbuns com nota.</div>
                )}
              </div>
            </section>

            <section className="section" ref={albumsRef}>
              <div className="section-head">
                <h2 className="section-title">Melhores álbuns</h2>
              </div>
              <div className="card">
                <Bars
                  domain={[0, max]}
                  data={stats.bestAlbums.slice(0, albumsShown).map((a) => ({
                    id: a.id,
                    label: a.name,
                    sub: [a.artist, a.year].filter(Boolean).join(" · "),
                    value: a.score!,
                    display: fmtScore(a.score),
                    href: `/album/${a.id}`,
                  }))}
                />
                <More shown={albumsShown} total={stats.bestAlbums.length} onChange={setAlbumsShown} section={albumsRef} />
              </div>
            </section>

            {stats.genresByCount.length > 0 && (
              <section className="section">
                <div className="section-head">
                  <h2 className="section-title">Gêneros</h2>
                </div>
                <div className="card">
                  <Toggle
                    value={genreMode}
                    onChange={setGenreMode}
                    options={[
                      ["qtd", "Mais presentes"],
                      ["nota", "Maior média"],
                    ]}
                  />
                  <Bars
                    domain={genreMode === "nota" ? [0, max] : undefined}
                    data={groupBars(genreMode === "qtd" ? stats.genresByCount : stats.genresByAvg, genreMode, (g) => `/albuns?q=${encodeURIComponent(g.key)}`)}
                  />
                  <div className="chart-note">
                    {genreMode === "qtd"
                      ? "Álbuns em cada gênero (um álbum pode ter mais de um)."
                      : "Média dos álbuns com nota, só gêneros com 3 ou mais."}
                  </div>
                </div>
              </section>
            )}

            {stats.decades.length > 0 && (
              <section className="section">
                <div className="section-head">
                  <h2 className="section-title">Décadas</h2>
                </div>
                <div className="card">
                  <Toggle
                    value={decadeMode}
                    onChange={setDecadeMode}
                    options={[
                      ["qtd", "Álbuns"],
                      ["nota", "Média"],
                    ]}
                  />
                  <Bars
                    domain={decadeMode === "nota" ? [0, max] : undefined}
                    data={groupBars(stats.decades, decadeMode, (g) => `/albuns?q=${encodeURIComponent(g.key)}&ordem=nota`)}
                  />
                </div>
              </section>
            )}

            {stats.years.length > 1 && (
              <section className="section">
                <div className="section-head">
                  <h2 className="section-title">Anos</h2>
                </div>
                <div className="card">
                  <Columns
                    height={120}
                    labelEvery={Math.max(1, Math.ceil(stats.years.length / 6))}
                    data={stats.years.map((g) => ({
                      label: g.key,
                      value: g.count,
                      readout: g.key,
                      detail: `${plural(g.count, "álbum", "álbuns")}${g.avg !== null ? ` · média ${fmtScore(g.avg)}` : ""}`,
                    }))}
                    caption="Álbuns por ano de lançamento. Toque numa coluna para ver o ano."
                  />
                </div>
              </section>
            )}
          </>
        )}
      </LoadState>
    </main>
  );
}
