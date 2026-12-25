import React from 'react';

// The drawing of the page "Uncensored": an OPEN padlock with a loose chain, in lines only (stroke, no fill), made in SVG
// here so that it stays sharp at every size and needs no file. The colours come from the page (currentColor for the
// lines, --ember for the shackle and the keyhole). Decorative: aria-hidden, the page says everything in words.

// the loose chain: links along a curve, each turned to the direction of the curve, flat and edge-on ones alternating
const CURVE = [[196, 44], [92, 20], [44, 150], [64, 272]]; // cubic Bezier: from the shackle down to the ground
function bezier(t) {
  const [p0, p1, p2, p3] = CURVE;
  const u = 1 - t;
  const f = (i) => u ** 3 * p0[i] + 3 * u * u * t * p1[i] + 3 * u * t * t * p2[i] + t ** 3 * p3[i];
  const d = (i) => 3 * u * u * (p1[i] - p0[i]) + 6 * u * t * (p2[i] - p1[i]) + 3 * t * t * (p3[i] - p2[i]);
  return { x: f(0), y: f(1), angle: (Math.atan2(d(1), d(0)) * 180) / Math.PI };
}
const LINKS = Array.from({ length: 9 }, (_, i) => ({ ...bezier(0.04 + i * 0.105), flat: i % 2 === 0 }));
// two links that already lie on the ground
const GROUND = [{ x: 76, y: 283, angle: 4, flat: true }, { x: 105, y: 285, angle: -3, flat: false }];

function Link({ x, y, angle, flat }) {
  return (
    <g transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${angle.toFixed(1)})`}>
      {flat ? (
        <>
          <rect x="-19" y="-10" width="38" height="20" rx="10" />
          <rect x="-12" y="-4.5" width="24" height="9" rx="4.5" opacity="0.45" />
        </>
      ) : (
        <ellipse cx="0" cy="0" rx="9" ry="10" />
      )}
    </g>
  );
}

export default function UncensoredLock({ className }) {
  return (
    <svg className={className} viewBox="0 0 400 310" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true" focusable="false" data-testid="uncensored-lock">
      <line x1="30" y1="294" x2="372" y2="294" opacity="0.35" strokeDasharray="2 7" />
      <g opacity="0.8" strokeWidth="2">
        {LINKS.map((l, i) => <Link key={`c${i}`} {...l} />)}
        {GROUND.map((l, i) => <Link key={`g${i}`} {...l} />)}
      </g>
      {/* the open shackle: the left leg stays in the body, the right one is lifted out of its hole */}
      <g stroke="var(--ember, #e0894b)" strokeWidth="3">
        <path d="M155 152 V98 A50 50 0 0 1 255 98 V124" />
        <path d="M165 152 V98 A40 40 0 0 1 245 98 V124" />
        <path d="M245 124 H255" />
      </g>
      <path d="M245 152 H255" opacity="0.55" />
      {/* the body, a plate with a second edge and four screws */}
      <rect x="130" y="152" width="150" height="132" rx="16" strokeWidth="3" />
      <rect x="141" y="163" width="128" height="110" rx="9" opacity="0.4" strokeWidth="1.6" />
      <g strokeWidth="1.6" opacity="0.6">
        <circle cx="152" cy="174" r="3" /><circle cx="258" cy="174" r="3" /><circle cx="152" cy="262" r="3" /><circle cx="258" cy="262" r="3" />
      </g>
      <g stroke="var(--ember, #e0894b)" strokeWidth="2.6">
        <circle cx="205" cy="208" r="13" />
        <path d="M205 221 L198 250 H212 Z" />
      </g>
    </svg>
  );
}

/** A small open padlock for the entry card and the plates (24 x 24, lines only). */
export function MiniLock({ size = 22, className }) {
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <rect x="4.5" y="11" width="15" height="10" rx="2.2" />
      <path d="M8 11 V7.2 a4 4 0 0 1 8 0 V8.4" />
      <circle cx="12" cy="15.6" r="1.4" />
    </svg>
  );
}
