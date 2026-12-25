// Isometric textbooks with a mortarboard and a dotted flight path.
export default function Illustration() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 520 460"
      className="w-full max-w-[520px] mx-auto"
    >
      <defs>
        <linearGradient id="cap">
          <stop stopColor="#4d5adb" />
          <stop offset="1" stopColor="#15195a" />
        </linearGradient>
        <linearGradient id="paper">
          <stop stopColor="#fff" />
          <stop offset="1" stopColor="#becaf5" />
        </linearGradient>
        <pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">
          <circle cx="4" cy="4" r="1.6" fill="#b6c6ff" />
        </pattern>
      </defs>
      <circle cx="260" cy="234" r="197" fill="#e2eaff" />
      <path fill="url(#dots)" d="M30 90h128v108H30zM390 272h110v100H390z" />
      <ellipse
        cx="260"
        cy="392"
        rx="158"
        ry="20"
        fill="#233fa5"
        opacity=".19"
        style={{ filter: "blur(13px)" }}
      />
      {["#354aec", "#10a9ac", "#647afa"].map((color, i) => (
        <g key={color} transform={`translate(${[0, 15, -4][i]} ${-55 * i})`}>
          <path
            fill={color}
            d="M78 307l186-70 170 63v44l-192 75-164-66q-22-24 0-46"
          />
          <path
            fill="url(#paper)"
            d="M242 378l187-73q-8 17 0 35l-187 73q-14-18 0-35"
          />
          <path
            fill="#11195f"
            opacity=".28"
            d="M78 307l164 65q-20 22 0 47L78 353q-22-24 0-46"
          />
          <path fill={color} d="M78 307l186-70 170 63-192 72z" />
          <path
            stroke="white"
            opacity=".75"
            strokeWidth="4"
            fill="none"
            d="M102 319q-13 18 0 41m10-37q-13 18 0 41m96-4q-13 18 0 41"
          />
          <path stroke="#a2b1eb" d="M245 389l175-68m-169 76 173-67" />
        </g>
      ))}
      <path fill="#ffad36" d="M337 243l32-13v65l-16-6-16 18z" />
      <path fill="url(#cap)" d="M156 108v74q95 72 193 0v-74z" />
      <path fill="#121857" d="M85 105l167-66 172 66v10l-172 67-167-67z" />
      <path fill="url(#cap)" d="M85 105l167-66 172 66-172 66z" />
      <path
        d="M251 104l-119 13v78"
        fill="none"
        stroke="#ffbd41"
        strokeWidth="6"
        strokeLinejoin="round"
      />
      <ellipse cx="251" cy="103" rx="13" ry="7" fill="#ffce54" />
      <circle cx="132" cy="183" r="9" fill="#f9a020" />
      <path fill="#ffbc31" d="M122 221q10-68 21 0z" />
      <path
        d="M376 213q85 6 84-39t-31-4 66-70"
        fill="none"
        stroke="#7586ee"
        strokeDasharray="5 5"
        strokeWidth="2"
      />
      <path fill="#4562ed" d="M430 74l82-24-25 71-16-33-41-14" />
      <path fill="#afbfff" d="M471 88l41-38-54 33v24z" />
      {[
        [60, 145],
        [410, 384],
        [371, 38],
        [40, 261],
      ].map(([x, y], i) => (
        <path
          key={x}
          transform={`translate(${x} ${y}) scale(${1 - i * 0.15})`}
          fill={i % 2 ? "#4762ef" : "#ffac22"}
          d="M0-22Q2-2 18 0Q2 2 0 22Q-2 2-18 0Q-2-2 0-22"
        />
      ))}
    </svg>
  );
}
