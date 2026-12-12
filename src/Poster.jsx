import React from "react";
const inks = [
  ["#272080", "#ff7055"],
  ["#f9b6cf", "#901435"],
  ["#c6ed62", "#164d41"],
  ["#ff733f", "#241a28"],
  ["#fadc70", "#ae382d"],
  ["#193643", "#86d8e9"],
];
export default function Poster({ event }) {
  const style = (event.id - 1) % 6;
  const [paper, ink] = inks[style];
  const marks = Array.from({ length: 17 }, (_, i) => i);
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 400 176"
      className="w-full"
      style={{ background: paper, color: ink }}
    >
      <g fill="currentColor">
        {marks
          .map(
            (i) =>
              [
                <ellipse
                  cx="245"
                  cy="88"
                  rx="134"
                  ry="44"
                  transform={"rotate(" + i * 11 + " 245 88)"}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="3"
                />,
                <circle
                  cx={115 + i * 17}
                  cy={80 + Math.sin(i * 0.36) * 53}
                  r={56 - i}
                  stroke={paper}
                  strokeWidth="2"
                />,
                <rect
                  x={90 + i * 18}
                  y={-25 + i * 5}
                  width="12"
                  height="172"
                  rx="6"
                  transform="rotate(32 240 88)"
                />,
                <circle
                  cx="236"
                  cy="130"
                  r={164 - i * 9}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="5"
                />,
                <rect
                  x="142"
                  y="0"
                  width="176"
                  height="176"
                  transform={"rotate(" + i * 5 + " 230 88) scale(1)"}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="3"
                />,
                <ellipse
                  cx={120 + i * 15}
                  cy="88"
                  rx="14"
                  ry={12 + 72 * Math.abs(Math.cos(i * 0.36))}
                />,
              ][style],
          )
          .map((shape, i) => React.cloneElement(shape, { key: i }))}
        <text
          x="16"
          y="25"
          fontFamily="monospace"
          fontWeight="bold"
          fontSize="13"
        >
          {event.category.toUpperCase().slice(0, 11)}
        </text>
        <text x="16" y="157" fontSize="13" fontFamily="monospace">
          № {String(event.id).padStart(2, "0")}
        </text>
      </g>
    </svg>
  );
}
