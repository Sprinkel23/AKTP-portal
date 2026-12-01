import React from "react";

function ShapeToken({ shape, cx, cy, r = 10, fill = "#2563EB" }) {
  const s = String(shape || "star").toLowerCase();
  if (s === "circle" || s === "ball" || s === "dot" || s === "apple") {
    return <circle cx={cx} cy={cy} r={r} fill={fill} stroke="#0A2463" strokeWidth="1.2" />;
  }
  if (s === "square" || s === "box" || s === "block") {
    return <rect x={cx - r} y={cy - r} width={r * 2} height={r * 2} fill={fill} stroke="#0A2463" strokeWidth="1.2" />;
  }
  if (s === "rectangle" || s === "rect") {
    return <rect x={cx - r * 1.4} y={cy - r * 0.85} width={r * 2.8} height={r * 1.7} fill={fill} stroke="#0A2463" strokeWidth="1.2" />;
  }
  if (s === "triangle" || s === "cone") {
    const pts = `${cx - r},${cy + r * 0.85} ${cx + r},${cy + r * 0.85} ${cx},${cy - r}`;
    return <polygon points={pts} fill={fill} stroke="#0A2463" strokeWidth="1.2" />;
  }
  const pts = [];
  for (let k = 0; k < 10; k += 1) {
    const ang = ((k * 36 - 90) * Math.PI) / 180;
    const rad = k % 2 === 0 ? r : r * 0.44;
    pts.push(`${(cx + rad * Math.cos(ang)).toFixed(1)},${(cy + rad * Math.sin(ang)).toFixed(1)}`);
  }
  return <polygon points={pts.join(" ")} fill="#F59E0B" stroke="#0A2463" strokeWidth="1" />;
}

export default function QuestionDiagram({ spec }) {
  if (!spec || !spec.kind) return null;
  const kind = String(spec.kind).toLowerCase();

  return (
    <div className="my-2 inline-block rounded-xl border border-slate-300 bg-slate-50 p-2">
      <svg viewBox="0 0 280 82" className="w-[260px] sm:w-[290px] h-auto block">
        <rect x="1" y="1" width="278" height="80" rx="8" fill="#F8FAFC" stroke="#CBD5E1" strokeWidth="1" />

        {kind === "count_shapes" && (() => {
          const leftN = Math.max(1, Math.min(8, Number(spec.left_count || 3)));
          const rightN = Math.max(0, Math.min(8, Number(spec.right_count || 0)));
          const op = spec.operator || (rightN > 0 ? "+" : "none");
          const shape = spec.shape || "star";
          const leftItems = Array.from({ length: leftN }).map((_, i) => {
            const col = leftN > 4 ? i % 4 : i;
            const cy = leftN > 4 ? (i < 4 ? 25 : 55) : 41;
            return <ShapeToken key={`l-${i}`} shape={shape} cx={22 + col * 24} cy={cy} r={8.5} fill={spec.color || "#2563EB"} />;
          });
          const opX = 24 + (leftN > 4 ? 4 : leftN) * 24 + 8;
          const rightItems = rightN > 0 && op !== "none"
            ? Array.from({ length: rightN }).map((_, j) => {
                const col = rightN > 4 ? j % 4 : j;
                const cy = rightN > 4 ? (j < 4 ? 25 : 55) : 41;
                return <ShapeToken key={`r-${j}`} shape={shape} cx={opX + 24 + col * 24} cy={cy} r={8.5} fill="#16A34A" />;
              })
            : null;
          return (
            <>
              {leftItems}
              {rightN > 0 && op !== "none" && (
                <text x={opX} y="47" fontSize="18" fontWeight="bold" fill="#0A2463">{op}</text>
              )}
              {rightItems}
            </>
          );
        })()}

        {kind === "identify_shapes" && (() => {
          const shapes = spec.shapes || ["circle", "triangle", "square", "rectangle"];
          const palette = ["#2563EB", "#EA580C", "#16A34A", "#9333EA"];
          return shapes.slice(0, 4).map((sh, i) => {
            const cx = 38 + i * 66;
            return (
              <g key={i}>
                <ShapeToken shape={sh} cx={cx} cy={34} r={13} fill={palette[i % palette.length]} />
                <text x={cx - 8} y="68" fontSize="11" fontWeight="bold" fill="#0A2463">({String.fromCharCode(65 + i)})</text>
              </g>
            );
          });
        })()}

        {kind === "clock" && (() => {
          const hr = Number(spec.hour || 3) % 12;
          const mn = Number(spec.minute || 0) % 60;
          const cx = 52;
          const cy = 41;
          const rad = 31;
          const minAng = ((mn * 6 - 90) * Math.PI) / 180;
          const hrAng = (((hr + mn / 60) * 30 - 90) * Math.PI) / 180;
          return (
            <>
              <circle cx={cx} cy={cy} r={rad} fill="#FFFFFF" stroke="#0A2463" strokeWidth="2" />
              {Array.from({ length: 12 }).map((_, i) => {
                const n = i + 1;
                const a = ((n * 30 - 90) * Math.PI) / 180;
                const tx = cx + (rad - 7) * Math.cos(a);
                const ty = cy + (rad - 7) * Math.sin(a) + 3;
                return (
                  <text key={n} x={tx} y={ty} textAnchor="middle" fontSize="7.5" fontWeight="bold" fill="#334155">
                    {n}
                  </text>
                );
              })}
              <line x1={cx} y1={cy} x2={cx + 21 * Math.cos(minAng)} y2={cy + 21 * Math.sin(minAng)} stroke="#1E40AF" strokeWidth="1.8" strokeLinecap="round" />
              <line x1={cx} y1={cy} x2={cx + 13 * Math.cos(hrAng)} y2={cy + 13 * Math.sin(hrAng)} stroke="#7C1D24" strokeWidth="2.5" strokeLinecap="round" />
              <circle cx={cx} cy={cy} r="2.5" fill="#0A2463" />
              <text x="98" y="45" fontSize="11" fontWeight="bold" fill="#0A2463">
                Write Time: _____ : _____
              </text>
            </>
          );
        })()}

        {kind === "number_line" && (() => {
          const start = Number(spec.start || 0);
          const end = Number(spec.end || 10);
          const span = Math.max(2, end - start);
          const x0 = 20;
          const x1 = 260;
          const step = (x1 - x0) / span;
          const jf = Number(spec.jump_from ?? start) - start;
          const jt = Number(spec.jump_to ?? Math.min(end, start + 3)) - start;
          const jx1 = x0 + jf * step;
          const jx2 = x0 + jt * step;
          const mx = (jx1 + jx2) / 2;
          return (
            <>
              <line x1={x0} y1="54" x2={x1} y2="54" stroke="#0A2463" strokeWidth="1.5" />
              {Array.from({ length: span + 1 }).map((_, i) => {
                const tx = x0 + i * step;
                return (
                  <g key={i}>
                    <line x1={tx} y1="49" x2={tx} y2="59" stroke="#0A2463" strokeWidth="1.2" />
                    <text x={tx} y="71" textAnchor="middle" fontSize="9" fontWeight="bold" fill="#334155">
                      {start + i}
                    </text>
                  </g>
                );
              })}
              <path d={`M ${jx1} 49 Q ${mx} 12 ${jx2} 49`} fill="none" stroke="#7C1D24" strokeWidth="1.8" />
            </>
          );
        })()}

        {kind === "fractions" && (() => {
          const totalP = Math.max(2, Math.min(8, Number(spec.total_parts || 4)));
          const shadedP = Math.max(1, Math.min(totalP, Number(spec.shaded_parts || 2)));
          const pw = 180 / totalP;
          return (
            <>
              {Array.from({ length: totalP }).map((_, i) => (
                <rect
                  key={i}
                  x={20 + i * pw}
                  y="24"
                  width={pw}
                  height="32"
                  fill={i < shadedP ? "#93C5FD" : "#FFFFFF"}
                  stroke="#0A2463"
                  strokeWidth="1.3"
                />
              ))}
              <text x="212" y="45" fontSize="12" fontWeight="bold" fill="#0A2463">= ___ / {totalP}</text>
            </>
          );
        })()}

        {kind === "geometry" && (() => {
          const labels = spec.labels || ["Height = 3 cm", "Base = 4 cm", "Hypotenuse = ?"];
          return (
            <>
              <polygon points="30,66 116,66 30,18" fill="#EFF6FF" stroke="#0A2463" strokeWidth="1.8" />
              <rect x="30" y="58" width="8" height="8" fill="none" stroke="#0A2463" strokeWidth="1" />
              <text x="132" y="28" fontSize="10.5" fontWeight="bold" fill="#0A2463">{labels[0] || ""}</text>
              <text x="132" y="46" fontSize="10.5" fontWeight="bold" fill="#334155">{labels[1] || ""}</text>
              <text x="132" y="64" fontSize="10.5" fontWeight="bold" fill="#7C1D24">{labels[2] || ""}</text>
            </>
          );
        })()}
      </svg>
    </div>
  );
}
