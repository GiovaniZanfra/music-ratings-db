"use client";

import Link from "next/link";
import { useState } from "react";

// Two single-series chart forms, plain HTML: columns (a distribution over an
// ordered axis) and horizontal bars (a ranking). One accent hue; text stays
// in text colors. Tapping a column shows its value in the readout line
// (the phone's stand-in for a hover tooltip); every chart has a table view.

export type Column = { label: string; value: number; readout: string; detail?: string };

export function Columns({
  data,
  height = 140,
  labelEvery = 1,
  initial,
  caption,
}: {
  data: Column[];
  height?: number;
  labelEvery?: number;
  initial?: number;
  caption: string;
}) {
  const max = Math.max(1, ...data.map((d) => d.value));
  const peak = data.findIndex((d) => d.value === max);
  const [sel, setSel] = useState(initial ?? peak);
  const s = data[sel] ?? data[0];
  const ticks = niceTicks(max);
  const [table, setTable] = useState(false);

  return (
    <figure style={{ margin: 0 }}>
      <div className="chart-readout" aria-live="polite">
        {s && (
          <>
            <strong>{s.readout}</strong>
            <span>{s.detail}</span>
          </>
        )}
      </div>
      <div className="columns" style={{ height }}>
        {ticks.slice(1).map((t) => (
          <div key={t} className="grid" style={{ bottom: `${(t / ticks[ticks.length - 1]) * 100}%` }} />
        ))}
        {data.map((d, i) => (
          <button
            key={d.label}
            className="col"
            aria-pressed={i === sel}
            aria-label={`${d.label}: ${d.readout}`}
            onClick={() => setSel(i)}
            onPointerEnter={(e) => e.pointerType === "mouse" && setSel(i)}
          >
            <span style={{ height: `${(d.value / ticks[ticks.length - 1]) * 100}%` }} />
          </button>
        ))}
      </div>
      <div className="col-labels" aria-hidden>
        {data.map((d, i) => (
          <span key={d.label}>{i % labelEvery === 0 ? d.label : ""}</span>
        ))}
      </div>
      <figcaption className="chart-note">{caption}</figcaption>
      <TableToggle open={table} onToggle={() => setTable(!table)}>
        <table className="data-table">
          <tbody>
            {data.map((d) => (
              <tr key={d.label}>
                <td>{d.label}</td>
                <td className="num">{d.readout}</td>
                <td className="num muted">{d.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableToggle>
    </figure>
  );
}

export type Bar = { id?: string; label: string; sub?: string; value: number; display: string; href?: string };

export function Bars({ data, domain }: { data: Bar[]; domain?: [number, number] }) {
  const [lo, hi] = domain ?? [0, Math.max(1, ...data.map((d) => d.value))];
  return (
    <div className="bars">
      {data.map((d) => {
        const pct = Math.max(0, Math.min(1, (d.value - lo) / (hi - lo))) * 100;
        const body = (
          <>
            <div className="bar-label">
              <div className="bar-name">{d.label}</div>
              {d.sub && <div className="bar-sub">{d.sub}</div>}
            </div>
            <div className="bar-track">
              <span style={{ width: `calc((100% - 44px) * ${pct / 100})` }} />
              <span className="bar-value">{d.display}</span>
            </div>
          </>
        );
        return d.href ? (
          <Link key={d.id ?? d.label} href={d.href} className="bar-row">
            {body}
          </Link>
        ) : (
          <div key={d.id ?? d.label} className="bar-row">
            {body}
          </div>
        );
      })}
    </div>
  );
}

function TableToggle({ open, onToggle, children }: { open: boolean; onToggle: () => void; children: React.ReactNode }) {
  return (
    <div className="table-toggle">
      <button className="text-btn" onClick={onToggle} aria-expanded={open} style={{ fontSize: 13.5 }}>
        {open ? "Esconder tabela" : "Ver tabela"}
      </button>
      {open && children}
    </div>
  );
}

function niceTicks(max: number): number[] {
  const rough = max / 3;
  const pow = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * pow).find((s) => s >= rough) ?? rough;
  const out = [0];
  while (out[out.length - 1] < max) out.push(out[out.length - 1] + step);
  return out;
}
