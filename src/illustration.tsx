// A geometry worksheet tucked into an indigo pocket folder.
export default function Illustration() {
  return (
    <svg aria-hidden="true" viewBox="0 0 480 370" className="art">
      <defs>
        <pattern id="grid" width="14" height="14" patternUnits="userSpaceOnUse">
          <path d="M0 14V0H14" stroke="#c0cafb" fill="none" />
        </pattern>
        <linearGradient id="cover" x2=".75" y2="1">
          <stop stopColor="#646bfa" />
          <stop offset="1" stopColor="#3332ba" />
        </linearGradient>
      </defs>
      <g transform="rotate(-8 235 190)">
        <rect x="75" y="98" width="332" height="226" rx="18" fill="#232388" />
        <path fill="#232388" d="M75 116V87q0-16 16-16h94l35 38z" />
        <rect
          x="132"
          y="46"
          width="235"
          height="240"
          rx="11"
          fill="#91ddcf"
          transform="rotate(22 249 160)"
        />
        <g transform="rotate(13 246 156)">
          <rect
            x="119"
            y="23"
            width="247"
            height="249"
            rx="10"
            fill="#fff"
            stroke="#c1c8e4"
          />
          <path stroke="#252672" strokeWidth="8" d="M141 49h108" />
          <path stroke="#adb6da" strokeWidth="4" d="M141 65h65m110-15h28" />
          <rect x="141" y="82" width="203" height="112" fill="#f3f6ff" />
          <rect x="141" y="82" width="203" height="112" fill="url(#grid)" />
          <path
            d="M172 169l90-68 50 68z"
            fill="#626af52b"
            stroke="#383bce"
            strokeWidth="3"
          />
          <path d="M262 101v68" stroke="#383bce" strokeDasharray="5 4" />
          <path d="M250 169v-12h12" stroke="#383bce" fill="none" />
          <path stroke="#adb6da" strokeWidth="5" d="M141 210h168m-168 15h91" />
        </g>
        <path
          fill="url(#cover)"
          d="M75 306 49 177q-3-15 14-15h122q12 0 20 11l16 20h163q14 0 17 15l6 96q2 20-17 20H93q-15 0-18-18"
        />
        <path fill="white" d="M102 285l20-40h10l20 40h-12l-13-28-13 28z" />
        <path fill="#a5f1df" d="m119 283 8-14 8 14-8-3z" />
        <path stroke="#b7c2ff" strokeWidth="4" d="M304 288h74m-48-11h48" />
      </g>
      <g transform="translate(413 103) rotate(24)">
        <rect width="22" height="188" rx="6" fill="#ffbc55" />
        <path fill="#e3892b" d="M14 20h8v164h-8z" />
        <path fill="#ffdfb0" d="M0 184h22l-11 29z" />
        <path fill="#191c53" d="M7 202h8l-4 11zM0 15h22v8H0z" />
      </g>
      <path
        fill="none"
        stroke="#5053d6"
        strokeWidth="4"
        strokeLinecap="round"
        d="M52 95 30 81m46-6-8-24m-28 69-24-1"
      />
    </svg>
  );
}
