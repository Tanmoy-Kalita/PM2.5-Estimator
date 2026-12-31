import React from "react";

// An original, layered illustration of Pune's hills and river. Stable geometry
// keeps the city still while the estimated concentration changes the haze.
const rand = (i) => Math.sin(i * 327.14 + 235.2) * 0.5 + 0.5;
function Skyline({ y, color, scale, seed }) {
  return (
    <g fill={color}>
      {Array.from({ length: 56 }, (_, i) => {
        const x = i * 12 - 4,
          w = 6 + rand(i + seed + 3) * 17,
          h = (6 + rand(i * 9 + seed) * 29) * scale;
        return (
          <g key={i} transform={"translate(" + x + " " + (y - h) + ")"}>
            <rect width={w} height={h + 12} />
            <rect x={w * 0.25} y="-3" width={w * 0.4} height="5" />
            <rect
              x={w * 0.69}
              width={w * 0.31}
              height={h}
              fill="#173f45"
              opacity=".13"
            />
            {Array.from({ length: Math.floor(h / 6) }, (_, j) => (
              <path
                key={j}
                d={"M2 " + (5 + j * 6) + "h" + w * 0.53}
                stroke="#f8f8cd"
                opacity=".38"
                strokeWidth="1.7"
                strokeDasharray="2 2"
              />
            ))}
          </g>
        );
      })}
    </g>
  );
}
function Trees({ x, y, count, scale, fill }) {
  return (
    <g fill={fill}>
      {Array.from({ length: count }, (_, i) => {
        const r = (3 + rand(i * 4 + count) * 9) * scale;
        return (
          <g
            key={i}
            transform={
              "translate(" + (x + 7 * i) + " " + (y + rand(i) * 5) + ")"
            }
          >
            <path d={"M-1 3V-" + r + "h2V3Z"} />
            <circle cy={-r} r={r} />
            <circle cx={r * 0.6} cy={-r * 1.5} r={r * 0.65} />
          </g>
        );
      })}
    </g>
  );
}
export default React.memo(function Landscape({ level }) {
  const warm = level >= 2;
  return (
    <svg
      className="landscape"
      viewBox="0 0 660 253"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor={warm ? "#fff7e9" : "#e0f4f1"} stopOpacity="0" />
          <stop offset=".52" stopColor={warm ? "#ffd5aa" : "#c6e8e4"} />
          <stop offset=".86" stopColor="#fbf5cf" />
        </linearGradient>
        <linearGradient id="water" x2="0" y2="1">
          <stop stopColor="#8dc6bb" />
          <stop offset="1" stopColor="#459994" />
        </linearGradient>
        <radialGradient id="halo">
          <stop stopColor="#ffeda8" />
          <stop offset="1" stopColor="#fff4c2" stopOpacity="0" />
        </radialGradient>
        <g id="temple">
          <path d="M-21 0v-11h42V0M-24-11l5-4h38l5 4M-14-15l4-4h20l4 4M-9-19l3-5h12l3 5M-7-24l4-7h6l4 7M-3-31l3-9 3 9M-1-38v-10l8 3-6 2v5" />
          <path
            d="M-16 0v-7h3v7M-2 0v-9h4v9M13 0v-7h3v7"
            opacity=".6"
            fill="#ffd4a6"
          />
        </g>
      </defs>
      <path fill="url(#sky)" d="M0 0H660V200H0Z" />
      <circle cx="490" cy="94" r="113" fill="url(#halo)" opacity=".8" />
      <circle cx="490" cy="94" r="47" fill="#fffbd9" />
      <g fill="white" opacity=".58">
        <path d="M-28 67q50-5 64-3 28-21 58-1 32-2 47 4Zm296 25q39-6 61-5 20-11 40 0 25-1 60 5Zm226-25q32-4 55-4 18-16 44-4 27-2 64 8Z" />
      </g>
      <g
        transform="translate(117 0)"
        fill="none"
        stroke="#346365"
        strokeWidth="1.8"
        strokeLinecap="round"
      >
        <path d="M139 63q6 0 10 5 1-6 8-9m14 18q4-2 8 2 1-4 6-7m2-26q5-2 9 2 1-4 7-7m168 38q5-1 9 3 2-6 8-7" />
      </g>
      <path
        fill={warm ? "#dbb390" : "#a6d1ca"}
        d="M0 83L40 88 57 104 85 108 100 105 125 112 161 111 193 125 217 124 242 118 255 120 284 106 302 105 339 125 388 113 414 117 446 101 471 107 487 110 505 109 541 92 567 96 597 76 631 72 660 66V210H0Z"
      />
      <path
        fill={warm ? "#bfa387" : "#83bbb3"}
        d="M0 116L65 111 92 118 122 128 147 126 178 134 227 123 267 137 291 133 350 141 425 118 472 124 505 135 570 113 623 108 660 88V210H0Z"
      />
      <Skyline y={168} color="#73aaa4" scale={0.96} seed={1} />
      <path
        fill="#568e88"
        d="M-5 100L28 94 44 88 91 88 128 111 157 115 194 143 261 167 307 182H-5Z"
      />
      <g fill="#407c74">
        <use href="#temple" transform="translate(69 90) scale(.67)" />
        <use href="#temple" transform="translate(39 96) scale(.45)" />
        <path d="M0 104l50-13h45l28 21 45 13 51 34H0Z" />
      </g>
      <Skyline y={182} color="#438980" scale={0.78} seed={22} />
      <path fill="#2b6864" d="M660 104q-39 21-77 28l-64 28-74 22h215Z" />
      <Trees x={531} y={167} count={21} scale={1.25} fill="#2d716b" />
      <path d="M0 179H660V253H0Z" fill="url(#water)" />
      {Array.from({ length: 60 }, (_, i) => (
        <rect
          key={i}
          x={rand(i) * 650}
          y={182 + rand(i * 7) * 68}
          height={0.5 + rand(i * 2)}
          width={7 + rand(i * 3) * 78}
          rx="1"
          fill="#d2ebd8"
          opacity=".45"
        />
      ))}
      <path
        fill="#e5eecf"
        d="M431 183h106l-75 5 29 2-89 2 38-6Zm-18 15h78l-52 4h-49Zm4 14h-80l61-4Z"
        opacity=".65"
      />
      <g fill="#265f5d">
        <path d="M93 163H564V170H93Z" />
        <path stroke="#265f5d" strokeWidth="1.6" d="M100 158H557" />
        {Array.from({ length: 9 }, (_, i) => (
          <g key={i} transform={"translate(" + (93 + i * 52) + " 169)"}>
            <path d="M0 18v-21h52v21h-3C45-3 6-3 3 18Z" />
            <rect x="-4" y="15" width="8" height="4" />
            <path d="M0-6v-14h4v2H1v12Zm8 0v-5h2v5h10v-5h2v5h10v-5h2v5h10v-5h2v5Z" />
          </g>
        ))}
      </g>
      <path
        fill="#21615a"
        d="M0 159L180 183 272 203 199 208 270 227 138 253H0ZM660 152L561 169 463 192 596 200 487 216 560 222 419 253H660Z"
      />
      <Trees x={-4} y={179} count={27} scale={1.1} fill="#1b645e" />
      <Trees x={520} y={185} count={24} scale={1.45} fill="#205f59" />
      <path
        fill="#103f40"
        d="M0 184L180 205 107 210 182 224 236 225 306 253H0ZM660 187L552 212 600 223 420 253H660Z"
      />
      <Trees x={-7} y={203} count={19} scale={2.15} fill="#134943" />
      <Trees x={583} y={211} count={13} scale={2.3} fill="#103f40" />
    </svg>
  );
});
