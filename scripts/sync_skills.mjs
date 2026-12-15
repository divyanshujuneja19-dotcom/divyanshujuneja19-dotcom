import { readFile, writeFile } from "node:fs/promises";

const owner = process.env.GITHUB_USERNAME || "divyanshujuneja19-dotcom";
const token = process.env.GITHUB_TOKEN;
const headers = {
  Accept: "application/vnd.github+json",
  "X-GitHub-Api-Version": "2022-11-28",
  ...(token ? { Authorization: \`Bearer \${token}\` } : {})
};

async function github(path) {
  const response = await fetch(\`https://api.github.com\${path}\`, { headers });
  if (!response.ok) throw new Error(\`GitHub API \${response.status} for \${path}: \${await response.text()}\`);
  return response.json();
}

const config = JSON.parse(await readFile("skills.json", "utf8"));
const repos = await github(\`/users/\${owner}/repos?per_page=100&type=owner&sort=updated\`);
const ownedRepos = repos.filter(repo => !repo.fork && !repo.archived && !repo.disabled);
const totals = new Map();

for (const repo of ownedRepos) {
  const languages = await github(\`/repos/\${owner}/\${repo.name}/languages\`);
  for (const [language, bytes] of Object.entries(languages)) {
    totals.set(language, (totals.get(language) || 0) + bytes);
  }
}

const detected = [...totals.entries()]
  .sort((a,b) => b[1] - a[1])
  .map(([name]) => name);

const canonical = new Map();
for (const name of [...(config.featured || []), ...detected, ...(config.manual || [])]) {
  const key = name.trim().toLowerCase();
  if (name.trim() && !canonical.has(key)) canonical.set(key, name.trim());
}
const skills = [...canonical.values()].slice(0, Number(config.maxSkills) || 14);
if (!skills.length) throw new Error("No skills available; refusing to overwrite the banner.");

function escapeXml(value) {
  return value.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&apos;");
}

function badge(label, x, index) {
  const width = Math.max(74, Math.ceil(label.length * 7.2 + 30));
  const colors = [
    ["#123b49","#55eadc"],["#242044","#a78bfa"],["#34203c","#f0a0dc"],
    ["#123b49","#67e8f9"],["#242044","#a78bfa"]
  ][index % 5];
  return \`<g transform="translate(\${x} 0)" filter="url(#shadow)">
    <rect width="\${width}" height="34" rx="17" fill="\${colors[0]}" stroke="\${colors[1]}" stroke-width="1.2"/>
    <path d="M17 2H\${width-17}" stroke="#fff" stroke-opacity=".24" stroke-width="1.2" stroke-linecap="round"/>
    <text x="\${width/2}" y="22" text-anchor="middle" class="sans" font-size="12.5" font-weight="700" fill="#e8fbff">\${escapeXml(label)}</text>
  </g>\`;
}

const gap = 12;
let x = 0;
const badges = skills.map((label,index) => {
  const width = Math.max(74, Math.ceil(label.length * 7.2 + 30));
  const markup = badge(label,x,index);
  x += width + gap;
  return markup;
}).join("\\n");
const trackWidth = x;
const repeated = badges + "\\n" + skills.map((label,index) => {
  const offset = x;
  const width = Math.max(74, Math.ceil(label.length * 7.2 + 30));
  x += width + gap;
  return badge(label,offset,index);
}).join("\\n");

const file = "unified_3d_github_profile.svg";
let svg = await readFile(file,"utf8");
const start = svg.indexOf("<!-- skill pills -->");
const end = svg.indexOf("<!-- orbit geometry behind editor -->");
if (start < 0 || end < 0 || end <= start) throw new Error("Could not locate the banner skill-pills section.");
const replacement = \`<!-- LIVE SKILL CAROUSEL: GitHub repository languages + skills.json -->
<defs><clipPath id="skillCarouselClip"><rect x="82" y="476" width="492" height="42" rx="18"/></clipPath></defs>
<g clip-path="url(#skillCarouselClip)">
  <g class="skill-track">\${repeated}</g>
</g>
<!-- /LIVE SKILL CAROUSEL -->\\n\`;
svg = svg.slice(0,start) + replacement + svg.slice(end);
const css = \`
  .skill-track{animation:skill-marquee 30s linear infinite;will-change:transform}
  @keyframes skill-marquee{from{transform:translateX(0)}to{transform:translateX(-\${trackWidth}px)}}
  @media(prefers-reduced-motion:reduce){.skill-track{animation:none}}
\`;
if (!svg.includes(".skill-track{")) svg = svg.replace("</style>",css+"</style>");
await writeFile(file,svg,"utf8");
console.log(\`Updated animated skill carousel with \${skills.length} badges from \${ownedRepos.length} owned repositories. Detected languages: \${detected.join(", ") || "none"}\`);
