// A seeded illustration so routes and theme changes never shift the horizon.
export function Scenery() {
  let seed = 21;
  function rand() {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  }
  const layers = [
    "#78917a",
    "#536e60",
    "#344e45",
    "#213a34",
    "#102720",
    "#091915",
  ];
  return (
    <svg
      aria-hidden="true"
      className="scene"
      viewBox="0 0 800 940"
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#0c211e" />
          <stop offset=".4" stopColor="#3b6155" />
          <stop offset=".72" stopColor="#dcefa4" />
        </linearGradient>
        <radialGradient id="halo">
          <stop stopColor="#ebffad" stopOpacity=".38" />
          <stop offset="1" stopColor="#e5ffa4" stopOpacity="0" />
        </radialGradient>
        <filter id="grain">
          <feTurbulence
            baseFrequency=".74"
            numOctaves="3"
            stitchTiles="stitch"
          />
        </filter>
      </defs>
      <path fill="url(#sky)" d="M0 0h800v940H0z" />
      {Array.from({ length: 170 }, (_, i) => (
        <circle
          key={i}
          cx={rand() * 800}
          cy={rand() * 480}
          r={rand() * 1.4}
          fill="#fffbd9"
          opacity={rand()}
        />
      ))}
      <circle cx="495" cy="489" r="330" fill="url(#halo)" />
      <circle cx="495" cy="489" r="106" fill="#e5f9ac" />
      {[148, 185, 240].map((r) => (
        <circle
          key={r}
          cx="495"
          cy="489"
          r={r}
          stroke="#ebffc1"
          strokeOpacity=".21"
          fill="none"
        />
      ))}
      {layers.map((fill, l) => {
        const points = Array.from({ length: 401 }, (_, i) => {
          const x = i * 2;
          return (
            510 +
            l * 59 +
            Math.sin(x * 0.009 + l * 2) * 43 +
            Math.sin(x * 0.022 + l) * 14 +
            Math.sin(x * 0.041) * 5 +
            rand() * 7 -
            Math.abs(x - 410) * 0.17
          );
        });
        return (
          <g key={fill} fill={fill}>
            <path
              d={
                "M0 950" +
                points.map((y, i) => "L" + i * 2 + " " + y).join("") +
                "V950Z"
              }
            />
            {l > 1 &&
              points.map((y, i) => {
                const h =
                  (rand() ** 2 + 0.04) *
                  (l - 1) ** 2 *
                  (0.8 + Math.abs(i - 200) / 45);
                return (
                  <path
                    key={i}
                    transform={
                      "translate(" +
                      i * 2 +
                      " " +
                      (y + 7) +
                      ") scale(" +
                      h / 100 +
                      ")"
                    }
                    d="M0 -100L-10 -55L-6 -59L-16 -32L-9 -36L-21 0H21L9 -36L16 -32L6 -59L10 -55Z"
                  />
                );
              })}
          </g>
        );
      })}
      <path
        d="M0 767L215 739L332 664L400 657L426 670L403 682L382 729L296 757L241 892H0Z"
        fill="#091915"
      />
      <g fill="#071610" transform="translate(369 656)">
        <circle cy="-45" r="5" />
        <path d="M-6 -40Q0 -44 6 -39L9 -19L6 -16L10 1H4L0 -15L-4 1H-10L-6 -21L-11 -20L-12 -35Z" />
      </g>
      <path
        fill="#999"
        filter="url(#grain)"
        opacity=".13"
        d="M0 0h800v940H0z"
      />
    </svg>
  );
}
