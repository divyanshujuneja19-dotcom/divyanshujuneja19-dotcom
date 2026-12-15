import { readFile, rename, writeFile } from "node:fs/promises";

const file = process.argv[2] ?? "dist/github-contribution-grid-snake-dark.svg";
let svg = await readFile(file, "utf8");

// Recolor the contribution activity tiles from GitHub green to the cyan/blue profile theme.
svg = svg.replace(
  "--c1:#01311f;--c2:#034525;--c3:#0f6d31;--c4:#00c647",
  "--c1:#063b58;--c2:#075f86;--c3:#0b9fc2;--c4:#36e5ff"
);

const defs = `
<defs>
  <linearGradient id="snake-shell" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#e8ffff"/>
    <stop offset="0.16" stop-color="#67f5ff"/>
    <stop offset="0.48" stop-color="#08b9e8"/>
    <stop offset="0.78" stop-color="#0751a8"/>
    <stop offset="1" stop-color="#071b49"/>
  </linearGradient>
  <linearGradient id="snake-mid" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/>
    <stop offset="0.22" stop-color="#9ffaff"/>
    <stop offset="0.58" stop-color="#20cfff"/>
    <stop offset="1" stop-color="#0872c9"/>
  </linearGradient>
  <linearGradient id="snake-inner" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#c8ffff"/>
    <stop offset="0.35" stop-color="#4beaff"/>
    <stop offset="1" stop-color="#087fc4"/>
  </linearGradient>
  <linearGradient id="snake-core" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff"/>
    <stop offset="0.45" stop-color="#b8ffff"/>
    <stop offset="1" stop-color="#35caff"/>
  </linearGradient>
  <filter id="snake-depth" x="-100%" y="-100%" width="300%" height="300%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="1.6" result="blur"/>
    <feOffset in="blur" dx="0.8" dy="2.2" result="shadow"/>
    <feColorMatrix in="shadow" type="matrix"
      values="0 0 0 0 0.00  0 0 0 0 0.34  0 0 0 0 0.75  0 0 0 0.8 0" result="coloredShadow"/>
    <feGaussianBlur in="SourceGraphic" stdDeviation="1.1" result="glow"/>
    <feColorMatrix in="glow" type="matrix"
      values="0 0 0 0 0.02  0 0 0 0 0.78  0 0 0 0 1.00  0 0 0 0.8 0" result="cyanGlow"/>
    <feMerge>
      <feMergeNode in="coloredShadow"/>
      <feMergeNode in="cyanGlow"/>
      <feMergeNode in="SourceGraphic"/>
    </feMerge>
  </filter>
</defs>`;

const polish = `
.s{stroke:#b8fbff;stroke-width:.65;stroke-opacity:.92;stroke-linejoin:round;filter:url(#snake-depth)}
.s.s0{fill:url(#snake-shell);filter:url(#snake-depth)}
.s.s1{fill:url(#snake-mid);stroke:#eaffff;stroke-width:.45}
.s.s2{fill:url(#snake-inner);stroke:#ffffff;stroke-width:.3;stroke-opacity:.85}
.s.s3{fill:url(#snake-core);stroke:#ffffff;stroke-width:.25;stroke-opacity:.95}
`;

if (!svg.includes('id="snake-shell"')) {
  svg = svg.replace(/(<svg[^>]*>)/, `$1${defs}`);
  svg = svg.replace("</style>", `</style><style>${polish}</style>`);
  const tempFile = `${file}.enhanced.tmp`;
  await writeFile(tempFile, svg, "utf8");
  await rename(tempFile, file);
}
