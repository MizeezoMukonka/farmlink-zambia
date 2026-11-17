// Drawn scenes that fill a photo slot until a real photo is added to
// public/photos (see the README.txt in that folder).

const rows = (count, vx, vy, y0) =>
  Array.from({ length: count }, (_, i) => {
    const x = (i / (count - 1)) * 1500 - 350;
    return <line key={i} x1={x} y1={y0} x2={vx + (x - vx) * 0.06} y2={vy} />;
  });

function Tomato({ cx, cy, r = 20 }) {
  return (
    <g>
      <circle cx={cx} cy={cy} r={r} fill="#c93a25" />
      <circle cx={cx - r * 0.35} cy={cy - r * 0.35} r={r * 0.28} fill="#e8705b" />
      <path
        d={`M${cx - r * 0.5} ${cy - r * 0.85} l${r * 0.5} ${r * 0.3} l${r * 0.5} -${r * 0.3}`}
        fill="none"
        stroke="#1e6b3a"
        strokeWidth={r * 0.22}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </g>
  );
}

function Crate({ x, y, w, h, tomatoes }) {
  return (
    <g>
      {tomatoes.map(([tx, ty, tr], i) => (
        <Tomato key={i} cx={x + tx} cy={y + ty} r={tr} />
      ))}
      <rect x={x} y={y + h * 0.32} width={w} height={h * 0.68} rx="6" fill="#8a5a33" />
      <rect x={x} y={y + h * 0.32} width={w} height={h * 0.14} fill="#a06c40" />
      {[0.25, 0.5, 0.75].map((f) => (
        <line key={f} x1={x + w * f} y1={y + h * 0.46} x2={x + w * f} y2={y + h} stroke="#6e4524" strokeWidth="4" />
      ))}
    </g>
  );
}

export function FieldScene() {
  return (
    <svg viewBox="0 0 800 640" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="800" height="640" fill="#f6e7b4" />
      <circle cx="590" cy="170" r="96" fill="#f3c24a" />
      <circle cx="590" cy="170" r="62" fill="#edb02a" />
      <path d="M0 330 Q150 250 330 318 T620 290 T800 310 V640 H0Z" fill="#a8d1a2" />
      <path d="M0 370 Q200 310 420 365 T800 345 V640 H0Z" fill="#63a874" />
      <path d="M0 410 L800 395 V640 H0Z" fill="#2f8049" />
      <g stroke="#1d5a32" strokeWidth="5" opacity="0.55">
        {rows(14, 400, 400, 640)}
      </g>
      <g fill="#c93a25">
        {[
          [120, 470, 9],
          [210, 520, 11],
          [300, 565, 13],
          [690, 480, 9],
          [610, 530, 11],
          [520, 580, 13],
        ].map(([x, y, r], i) => (
          <circle key={i} cx={x} cy={y} r={r} />
        ))}
      </g>
      <Crate
        x={300}
        y={470}
        w={210}
        h={150}
        tomatoes={[
          [30, 52, 25],
          [78, 44, 27],
          [128, 50, 25],
          [176, 56, 23],
          [54, 30, 23],
          [106, 24, 25],
          [154, 32, 23],
        ]}
      />
    </svg>
  );
}

export function MarketScene() {
  return (
    <svg viewBox="0 0 800 500" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="800" height="500" fill="#dff0e0" />
      <rect y="330" width="800" height="170" fill="#c9b48a" />
      <g>
        {Array.from({ length: 10 }, (_, i) => (
          <path key={i} d={`M${i * 80} 70 h80 v70 q-40 34 -80 0z`} fill={i % 2 ? "#ffffff" : "#c93a25"} />
        ))}
        <rect y="56" width="800" height="18" fill="#8a2a1b" />
      </g>
      <rect x="40" y="140" width="10" height="230" fill="#6e4524" />
      <rect x="750" y="140" width="10" height="230" fill="#6e4524" />
      <rect x="30" y="330" width="740" height="26" rx="4" fill="#8a5a33" />
      <rect x="50" y="356" width="700" height="130" fill="#a06c40" />
      <Crate
        x={80}
        y={228}
        w={190}
        h={130}
        tomatoes={[
          [28, 50, 22],
          [70, 42, 24],
          [112, 48, 22],
          [154, 52, 20],
          [50, 28, 20],
          [94, 22, 22],
        ]}
      />
      <g>
        <rect x="320" y="270" width="190" height="88" rx="6" fill="#8a5a33" />
        {[
          [350, 262],
          [392, 254],
          [434, 262],
          [476, 258],
        ].map(([x, y], i) => (
          <ellipse key={i} cx={x} cy={y} rx="22" ry="26" fill="#6b3f8a" />
        ))}
        {[
          [350, 262],
          [434, 262],
        ].map(([x, y], i) => (
          <path key={i} d={`M${x} ${y - 26} v-16`} stroke="#1e6b3a" strokeWidth="5" strokeLinecap="round" />
        ))}
      </g>
      <g>
        <rect x="550" y="270" width="190" height="88" rx="6" fill="#8a5a33" />
        {[0, 1, 2, 3, 4].map((i) => (
          <path key={i} d={`M${574 + i * 34} 276 q10 -60 0 -110 q-18 54 0 110z`} fill="#3f9a56" />
        ))}
      </g>
    </svg>
  );
}

export function CrateScene() {
  return (
    <svg viewBox="0 0 800 500" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="800" height="500" fill="#2f8049" />
      <path d="M0 360 Q200 300 400 350 T800 330 V500 H0Z" fill="#1e6b3a" />
      <circle cx="660" cy="110" r="60" fill="#edb02a" />
      <Crate
        x={190}
        y={150}
        w={420}
        h={300}
        tomatoes={[
          [60, 108, 46],
          [152, 96, 50],
          [250, 106, 48],
          [344, 112, 44],
          [104, 56, 44],
          [200, 46, 48],
          [296, 56, 44],
        ]}
      />
    </svg>
  );
}

export const SCENES = { field: FieldScene, market: MarketScene, crate: CrateScene };
