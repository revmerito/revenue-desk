interface Series {
  data: number[];
  color: string;
  dash?: boolean;
  area?: boolean;
}

export function LineChart({ labels, series, band, markers = [], yMin, yMax, yFmt, h = 230 }: {
  labels: string[];
  series: Series[];
  band?: { lo: number[]; hi: number[] };
  markers?: number[];
  yMin: number;
  yMax: number;
  yFmt: (v: number) => string;
  h?: number;
}) {
  const W = 760, H = h, pl = 64, pr = 14, pt = 10, pb = 30, n = labels.length;
  const X = (i: number) => pl + (W - pl - pr) * (n < 2 ? 0 : i / (n - 1));
  const Y = (v: number) => pt + (H - pt - pb) * (1 - (v - yMin) / (yMax - yMin || 1));
  const step = Math.ceil(n / 7);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Chart">
      {[0, 1, 2, 3, 4].map((t) => {
        const v = yMin + ((yMax - yMin) * t) / 4;
        return (
          <g key={t}>
            <line x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
            <text x={pl - 8} y={Y(v) + 4} textAnchor="end">{yFmt(v)}</text>
          </g>
        );
      })}
      {labels.map((l, i) => (i % step === 0 ? <text key={i} x={X(i)} y={H - 8} textAnchor="middle">{l}</text> : null))}
      {markers.map((i) => (
        <line key={"m" + i} x1={X(i)} x2={X(i)} y1={pt} y2={H - pb} stroke="var(--accent)" strokeDasharray="3 3" opacity=".7" />
      ))}
      {band && (
        <polygon
          points={band.hi.map((v, i) => `${X(i)},${Y(v)}`).join(" ") + " " + band.lo.map((v, i) => `${X(i)},${Y(v)}`).reverse().join(" ")}
          fill="var(--chart-band)"
        />
      )}
      {series.map((s, j) => {
        const pts = s.data.map((v, i) => `${X(i)},${Y(v)}`).join(" ");
        return (
          <g key={j}>
            {s.area && <polygon points={`${X(0)},${Y(yMin)} ${pts} ${X(n - 1)},${Y(yMin)}`} fill={s.color} opacity=".13" />}
            <polyline points={pts} fill="none" stroke={s.color} strokeWidth="2.2" strokeLinejoin="round" strokeDasharray={s.dash ? "5 4" : undefined} />
            <circle cx={X(n - 1)} cy={Y(s.data[n - 1])} r="3.5" fill={s.color} />
          </g>
        );
      })}
    </svg>
  );
}

export function BarChart({ labels, groups, colors, yFmt, h = 220, neg }: {
  labels: string[];
  groups: number[][];
  colors: string[];
  yFmt: (v: number) => string;
  h?: number;
  neg?: boolean;
}) {
  const W = 760, H = h, pl = 56, pr = 10, pt = 10, pb = 30, n = labels.length, k = groups.length;
  const all = groups.flat();
  const mx = Math.max(1, ...all) * 1.1;
  const mn = neg ? Math.min(0, ...all) * 1.2 - 0.5 : 0;
  const Y = (v: number) => pt + (H - pt - pb) * (1 - (v - mn) / (mx - mn));
  const bw = (W - pl - pr) / n, inner = (bw * 0.7) / k;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Bar chart">
      {[0, 1, 2, 3, 4].map((t) => {
        const v = mn + ((mx - mn) * t) / 4;
        return (
          <g key={t}>
            <line x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
            <text x={pl - 8} y={Y(v) + 4} textAnchor="end">{yFmt(v)}</text>
          </g>
        );
      })}
      {labels.map((l, i) => {
        const x0 = pl + bw * i + bw * 0.15;
        return (
          <g key={i}>
            {groups.map((gr, j) => {
              const v = gr[i], y1 = Y(Math.max(0, v)), y2 = Y(Math.min(0, v));
              return <rect key={j} x={x0 + inner * j} y={y1} width={inner - 2} height={Math.max(1, y2 - y1)} rx="2" fill={colors[j]} />;
            })}
            {(n <= 16 || i % 2 === 0) && <text x={pl + bw * i + bw / 2} y={H - 8} textAnchor="middle">{l}</text>}
          </g>
        );
      })}
    </svg>
  );
}

export function Legend({ items }: { items: [string, string][] }) {
  return (
    <div className="legend">
      {items.map(([c, l]) => (
        <span key={l}>
          <i style={{ background: c }} />
          {l}
        </span>
      ))}
    </div>
  );
}
