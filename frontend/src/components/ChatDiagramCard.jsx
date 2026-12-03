import React, { useRef } from "react";
import { Download } from "lucide-react";
import QuestionDiagram from "./QuestionDiagram";

const QUESTION_DIAGRAM_KINDS = new Set([
  "count_shapes",
  "identify_shapes",
  "clock",
  "number_line",
  "fractions",
  "geometry",
  "trace_pattern",
  "count_and_circle",
  "match_pictures",
  "odd_one_out",
  "fill_missing",
]);

export default function ChatDiagramCard({ diagram }) {
  const svgWrapRef = useRef(null);
  if (!diagram || !diagram.kind) return null;
  const kind = String(diagram.kind).toLowerCase();

  if (QUESTION_DIAGRAM_KINDS.has(kind)) {
    return (
      <div className="my-2 rounded-xl border border-blue-200 bg-white p-2.5 shadow-sm">
        {diagram.title && <div className="text-[11px] font-extrabold text-[#081B4B] mb-1">{diagram.title}</div>}
        <QuestionDiagram spec={diagram} />
      </div>
    );
  }

  const handleSaveSvg = () => {
    const svgEl = svgWrapRef.current?.querySelector("svg");
    if (!svgEl) return;
    const blob = new Blob([svgEl.outerHTML], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(diagram.title || kind).replace(/[^a-z0-9]+/gi, "_")}.svg`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <div className="my-2 rounded-xl border border-blue-200 bg-white p-3 shadow-sm space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div className="text-[11px] font-extrabold text-[#081B4B]">
          {diagram.title || "Labeled Visual Diagram"}
        </div>
        <button
          type="button"
          onClick={handleSaveSvg}
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-blue-50 hover:bg-blue-100 text-[#081B4B] text-[10px] font-bold shrink-0"
        >
          <Download className="w-3 h-3" /> Save Diagram
        </button>
      </div>

      <div ref={svgWrapRef} className="overflow-x-auto">
        <svg viewBox="0 0 360 190" className="w-full max-w-[360px] h-auto block rounded-lg border border-slate-200 bg-slate-50">
          <defs>
            <marker id="ak-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#0A2463" />
            </marker>
          </defs>

          {kind === "photosynthesis" && (
            <>
              <circle cx="48" cy="40" r="20" fill="#FACC15" stroke="#EA580C" strokeWidth="2" />
              <text x="48" y="43" textAnchor="middle" fontSize="9" fontWeight="bold" fill="#7C2D12">SUN</text>
              <line x1="72" y1="52" x2="128" y2="80" stroke="#EA580C" strokeWidth="2" strokeDasharray="4 3" markerEnd="url(#ak-arrow)" />
              <text x="86" y="54" fontSize="8.5" fontWeight="bold" fill="#B45309">Sunlight</text>

              <ellipse cx="185" cy="96" rx="68" ry="34" fill="#22C55E" stroke="#14532D" strokeWidth="2" />
              <line x1="120" y1="96" x2="252" y2="96" stroke="#14532D" strokeWidth="2" />
              <text x="185" y="90" textAnchor="middle" fontSize="10" fontWeight="bold" fill="#FFFFFF">Green Leaf</text>
              <text x="185" y="106" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#ECFDF5">(Chlorophyll)</text>

              <line x1="40" y1="108" x2="112" y2="102" stroke="#0284C7" strokeWidth="2" markerEnd="url(#ak-arrow)" />
              <text x="34" y="99" fontSize="9" fontWeight="bold" fill="#0369A1">CO2 (Air)</text>

              <line x1="185" y1="168" x2="185" y2="132" stroke="#2563EB" strokeWidth="2" markerEnd="url(#ak-arrow)" />
              <text x="185" y="180" textAnchor="middle" fontSize="9" fontWeight="bold" fill="#1D4ED8">Water (H2O) from Roots</text>

              <line x1="255" y1="84" x2="318" y2="62" stroke="#16A34A" strokeWidth="2" markerEnd="url(#ak-arrow)" />
              <text x="276" y="52" fontSize="9" fontWeight="bold" fill="#15803D">O2 Released</text>

              <line x1="255" y1="108" x2="315" y2="132" stroke="#7C3AED" strokeWidth="2" markerEnd="url(#ak-arrow)" />
              <text x="268" y="148" fontSize="9" fontWeight="bold" fill="#5B21B6">Glucose (Food)</text>
            </>
          )}

          {kind === "water_cycle" && (
            <>
              <circle cx="52" cy="36" r="18" fill="#FACC15" stroke="#EA580C" strokeWidth="2" />
              <text x="52" y="39" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#7C2D12">SUN</text>

              <rect x="20" y="138" width="130" height="36" rx="6" fill="#38BDF8" stroke="#0369A1" strokeWidth="1.5" />
              <text x="85" y="160" textAnchor="middle" fontSize="10" fontWeight="bold" fill="#FFFFFF">Lake / Ocean</text>

              <ellipse cx="265" cy="48" rx="52" ry="20" fill="#CBD5E1" stroke="#475569" strokeWidth="1.8" />
              <text x="265" y="52" textAnchor="middle" fontSize="9.5" fontWeight="bold" fill="#0F172A">Condensation (Clouds)</text>

              <line x1="88" y1="135" x2="210" y2="58" stroke="#EA580C" strokeWidth="2" strokeDasharray="4 3" markerEnd="url(#ak-arrow)" />
              <text x="115" y="92" fontSize="9" fontWeight="bold" fill="#C2410C">1. Evaporation ↑</text>

              <line x1="268" y1="70" x2="268" y2="128" stroke="#2563EB" strokeWidth="2" strokeDasharray="4 3" markerEnd="url(#ak-arrow)" />
              <text x="275" y="102" fontSize="9" fontWeight="bold" fill="#1D4ED8">3. Rain ↓</text>

              <rect x="200" y="138" width="136" height="36" rx="6" fill="#86EFAC" stroke="#15803D" strokeWidth="1.5" />
              <text x="268" y="159" textAnchor="middle" fontSize="9.5" fontWeight="bold" fill="#14532D">4. Collection / River</text>
              <line x1="198" y1="156" x2="154" y2="156" stroke="#0369A1" strokeWidth="2" markerEnd="url(#ak-arrow)" />
            </>
          )}

          {kind === "circuit" && (
            <>
              <rect x="75" y="40" width="210" height="105" rx="8" fill="none" stroke="#0F172A" strokeWidth="2.5" />
              {/* Battery on left */}
              <rect x="64" y="74" width="22" height="36" fill="#F8FAFC" />
              <line x1="65" y1="84" x2="85" y2="84" stroke="#DC2626" strokeWidth="3.5" />
              <line x1="70" y1="98" x2="80" y2="98" stroke="#0F172A" strokeWidth="2" />
              <text x="24" y="95" fontSize="9" fontWeight="bold" fill="#DC2626">Battery (+ / -)</text>
              {/* Switch on top */}
              <rect x="158" y="30" width="44" height="20" fill="#F8FAFC" />
              <line x1="160" y1="40" x2="196" y2="26" stroke="#0284C7" strokeWidth="2.5" />
              <text x="180" y="20" textAnchor="middle" fontSize="9" fontWeight="bold" fill="#0369A1">Switch</text>
              {/* Resistor / Bulb on right */}
              <circle cx="285" cy="92" r="18" fill="#FEF08A" stroke="#CA8A04" strokeWidth="2.2" />
              <text x="285" y="95" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#713F12">Bulb (R)</text>
              <text x="180" y="164" textAnchor="middle" fontSize="10" fontWeight="bold" fill="#081B4B">Current I = V / R (Ohm&apos;s Law)</text>
            </>
          )}

          {kind === "pythagoras" && (
            <>
              <polygon points="85,150 245,150 85,40" fill="#DBEAFE" stroke="#081B4B" strokeWidth="2.4" />
              <rect x="85" y="136" width="14" height="14" fill="none" stroke="#081B4B" strokeWidth="1.5" />
              <text x="58" y="98" textAnchor="end" fontSize="10.5" fontWeight="bold" fill="#081B4B">Height (a)</text>
              <text x="165" y="168" textAnchor="middle" fontSize="10.5" fontWeight="bold" fill="#081B4B">Base (b)</text>
              <text x="188" y="84" fontSize="10.5" fontWeight="bold" fill="#B91C1C">Hypotenuse (c)</text>
              <rect x="215" y="20" width="130" height="38" rx="6" fill="#FEF3C7" stroke="#D97706" strokeWidth="1.2" />
              <text x="280" y="43" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#92400E">c² = a² + b²</text>
            </>
          )}

          {kind === "circle" && (
            <>
              <circle cx="155" cy="95" r="62" fill="#EFF6FF" stroke="#081B4B" strokeWidth="2.2" />
              <circle cx="155" cy="95" r="3" fill="#081B4B" />
              <text x="145" y="92" fontSize="10" fontWeight="bold" fill="#081B4B">O</text>
              <line x1="155" y1="95" x2="217" y2="95" stroke="#DC2626" strokeWidth="2" />
              <text x="186" y="89" textAnchor="middle" fontSize="9.5" fontWeight="bold" fill="#B91C1C">Radius (r)</text>
              <line x1="93" y1="95" x2="217" y2="95" stroke="#2563EB" strokeWidth="1.2" strokeDasharray="3 2" />
              <line x1="108" y1="54" x2="202" y2="54" stroke="#16A34A" strokeWidth="2" />
              <text x="155" y="48" textAnchor="middle" fontSize="9" fontWeight="bold" fill="#15803D">Chord</text>
              <line x1="75" y1="157" x2="245" y2="157" stroke="#9333EA" strokeWidth="2" />
              <text x="265" y="160" fontSize="9" fontWeight="bold" fill="#6B21A8">Tangent (90° to r)</text>
              <text x="255" y="46" fontSize="9.5" fontWeight="bold" fill="#081B4B">Area = πr²</text>
              <text x="255" y="64" fontSize="9.5" fontWeight="bold" fill="#081B4B">C = 2πr</text>
            </>
          )}

          {kind === "atom" && (
            <>
              <circle cx="160" cy="95" r="70" fill="none" stroke="#94A3B8" strokeWidth="1.5" strokeDasharray="4 3" />
              <circle cx="160" cy="95" r="44" fill="none" stroke="#64748B" strokeWidth="1.5" strokeDasharray="4 3" />
              <circle cx="160" cy="95" r="18" fill="#EF4444" stroke="#7F1D1D" strokeWidth="2" />
              <text x="160" y="98" textAnchor="middle" fontSize="8" fontWeight="bold" fill="#FFFFFF">p⁺ + n⁰</text>
              <circle cx="160" cy="51" r="5" fill="#2563EB" />
              <circle cx="160" cy="139" r="5" fill="#2563EB" />
              <circle cx="90" cy="95" r="5" fill="#2563EB" />
              <circle cx="230" cy="95" r="5" fill="#2563EB" />
              <text x="242" y="98" fontSize="9" fontWeight="bold" fill="#1D4ED8">Electrons (e⁻)</text>
              <text x="22" y="34" fontSize="9.5" fontWeight="bold" fill="#7F1D1D">Nucleus (Protons + Neutrons)</text>
            </>
          )}

          {kind === "cell" && (
            <>
              <rect x="75" y="25" width="210" height="135" rx="28" fill="#DCFCE7" stroke="#15803D" strokeWidth="3" />
              <ellipse cx="155" cy="92" rx="28" ry="22" fill="#93C5FD" stroke="#1E3A8A" strokeWidth="2" />
              <text x="155" y="95" textAnchor="middle" fontSize="9" fontWeight="bold" fill="#1E3A8A">Nucleus</text>
              <ellipse cx="232" cy="68" rx="18" ry="9" fill="#FCA5A5" stroke="#991B1B" strokeWidth="1.5" />
              <text x="232" y="54" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#991B1B">Mitochondria</text>
              <ellipse cx="228" cy="126" rx="24" ry="14" fill="#BAE6FD" stroke="#0369A1" strokeWidth="1.5" />
              <text x="228" y="129" textAnchor="middle" fontSize="8.5" fontWeight="bold" fill="#0369A1">Vacuole</text>
              <text x="180" y="176" textAnchor="middle" fontSize="9.5" fontWeight="bold" fill="#14532D">Cell Membrane &amp; Cytoplasm</text>
            </>
          )}

          {kind === "reflection" && (
            <>
              <line x1="40" y1="145" x2="320" y2="145" stroke="#0F172A" strokeWidth="3" />
              <line x1="180" y1="30" x2="180" y2="145" stroke="#64748B" strokeWidth="1.5" strokeDasharray="4 4" />
              <text x="184" y="42" fontSize="9" fontWeight="bold" fill="#475569">Normal</text>
              <line x1="75" y1="45" x2="180" y2="145" stroke="#DC2626" strokeWidth="2.2" markerEnd="url(#ak-arrow)" />
              <text x="64" y="38" fontSize="9" fontWeight="bold" fill="#B91C1C">Incident Ray (∠i)</text>
              <line x1="180" y1="145" x2="285" y2="45" stroke="#16A34A" strokeWidth="2.2" markerEnd="url(#ak-arrow)" />
              <text x="242" y="38" fontSize="9" fontWeight="bold" fill="#15803D">Reflected Ray (∠r)</text>
              <text x="180" y="168" textAnchor="middle" fontSize="10" fontWeight="bold" fill="#081B4B">Plane Mirror (∠i = ∠r)</text>
            </>
          )}

          {kind === "flowchart" && (() => {
            const nodes = Array.isArray(diagram.nodes) && diagram.nodes.length
              ? diagram.nodes.slice(0, 4)
              : [
                  { step: "1. Concept", detail: diagram.title || "Main Idea" },
                  { step: "2. Principle", detail: "Key Rules & Formula" },
                  { step: "3. Application", detail: "Example & Exam Points" },
                ];
            const boxH = 32;
            const gap = 11;
            const startY = Math.max(10, (190 - nodes.length * (boxH + gap)) / 2);
            return nodes.map((nd, i) => {
              const y = startY + i * (boxH + gap);
              return (
                <g key={i}>
                  <rect x="20" y={y} width="320" height={boxH} rx="8" fill={i === 0 ? "#081B4B" : "#FFFFFF"} stroke="#081B4B" strokeWidth="1.5" />
                  <text x="32" y={y + 13} fontSize="9.5" fontWeight="bold" fill={i === 0 ? "#E8C547" : "#081B4B"}>
                    {String(nd.step || `Step ${i + 1}`).slice(0, 42)}
                  </text>
                  <text x="32" y={y + 25} fontSize="8.5" fill={i === 0 ? "#FFFFFF" : "#334155"}>
                    {String(nd.detail || "").slice(0, 58)}
                  </text>
                  {i < nodes.length - 1 && (
                    <line x1="180" y1={y + boxH} x2="180" y2={y + boxH + gap - 1} stroke="#081B4B" strokeWidth="1.6" markerEnd="url(#ak-arrow)" />
                  )}
                </g>
              );
            });
          })()}
        </svg>
      </div>
    </div>
  );
}
