/** Original card illustrations for the arcade. Decorative: each card already names its game. */
const INK = '#2f4133', GOLD = '#b58a55', CREAM = '#fffefa', TOMATO = '#c4492f', DOSA = '#d99a2b', LEAF = '#4c9a52'
const Frame = ({ children }: { children: React.ReactNode }) => <svg className="art" viewBox="0 0 120 72" aria-hidden="true">{children}</svg>

export const SnakeArtwork = () => <Frame>
  <path d="M12 54C24 62 32 34 46 40S62 60 74 42" fill="none" stroke={INK} strokeWidth="14" strokeLinecap="round" />
  <path d="M12 54C24 62 32 34 46 40S62 60 74 42" fill="none" stroke={LEAF} strokeWidth="11" strokeLinecap="round" />
  <path d="M84 39h8l4-3M92 39l4 3" fill="none" stroke={TOMATO} strokeWidth="2" strokeLinecap="round" />
  <ellipse cx="75" cy="39" rx="12" ry="10" fill="#5cab57" stroke={INK} strokeWidth="1.5" />
  {[34, 44].map(y => <g key={y}><circle cx="77" cy={y} r="3.4" fill={CREAM} /><circle cx="78" cy={y} r="1.7" fill={INK} /></g>)}
  <circle cx="106" cy="39" r="9" fill={TOMATO} /><path d="M106 30q1-6 7-6-1 6-7 6" fill={LEAF} />
</Frame>

export const MemoryArtwork = () => <Frame>
  {[[20, -8], [66, 8]].map(([x, tilt]) => <g key={x} transform={`rotate(${tilt} ${x + 17} 36)`}>
    <rect x={x} y="10" width="34" height="50" rx="6" fill={CREAM} stroke={GOLD} strokeWidth="2.5" />
    <path d={`M${x + 5} 43a12 13 0 0 1 24 0z`} fill="#f0ddb6" stroke={INK} strokeWidth="1.5" strokeLinejoin="round" />
    <path d={`M${x + 12} 34l3 4M${x + 17} 31v6M${x + 22} 34l-3 4`} fill="none" stroke={INK} strokeWidth="1.3" strokeLinecap="round" />
  </g>)}
  <path d="M60 30v12M54 36h12" stroke={GOLD} strokeWidth="2" strokeLinecap="round" />
</Frame>

export const CatchArtwork = () => <Frame>
  <circle cx="42" cy="14" r="8" fill={TOMATO} />
  <path d="M70 26a10 10 0 0 1 20 0z" fill="#f0ddb6" stroke={INK} strokeWidth="1.5" />
  <path d="M60 28l10 16H50z" fill={DOSA} />
  <path d="M42 26v7M80 7v7M60 14v8" stroke={GOLD} strokeWidth="2" strokeLinecap="round" />
  <path d="M28 52h64q-6 16-32 16T28 52z" fill={INK} />
  <ellipse cx="60" cy="52" rx="36" ry="6" fill={CREAM} stroke={GOLD} strokeWidth="2.5" />
</Frame>

export const StackArtwork = () => <Frame>
  <ellipse cx="60" cy="63" rx="44" ry="6" fill={CREAM} stroke={GOLD} strokeWidth="2" />
  {[[24, 50, 72], [30, 39, 62], [28, 28, 58], [38, 14, 50]].map(([x, y, w]) => <g key={y}>
    <rect x={x} y={y} width={w} height="10" rx="5" fill={DOSA} stroke={INK} strokeWidth="1.5" />
    <path d={`M${x + 10} ${y + 5}h8M${x + w - 20} ${y + 4}h6`} stroke="#8a5a14" strokeWidth="2" strokeLinecap="round" />
  </g>)}
</Frame>

export const MergeArtwork = () => <Frame>
  {[8, 40].map(x => <g key={x}><rect x={x} y="23" width="26" height="26" rx="5" fill={CREAM} stroke={GOLD} strokeWidth="2" />
    <circle cx={x + 13} cy="37" r="7" fill={TOMATO} /><path d={`M${x + 13} 30q1-5 6-5`} fill="none" stroke={LEAF} strokeWidth="2.5" strokeLinecap="round" /></g>)}
  <path d="M70 36h9m-4-5l5 5-5 5" fill="none" stroke={INK} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
  <rect x="84" y="20" width="32" height="32" rx="6" fill="#f0ddb6" stroke={GOLD} strokeWidth="2.5" />
  <path d="M90 37h20a10 9 0 0 1-20 0z" fill={INK} /><ellipse cx="100" cy="37" rx="10" ry="3.5" fill={DOSA} />
</Frame>

export const BricksArtwork = () => <Frame>
  {[0, 1].flatMap(r => [0, 1, 2, 3].map(c => <g key={`${r}${c}`}>
    <rect x={14 + c * 24} y={7 + r * 14} width="20" height="10" rx="3" fill={[[TOMATO, DOSA], [DOSA, LEAF]][r][c % 2]} />
    <circle cx={24 + c * 24} cy={12 + r * 14} r="2" fill={CREAM} />
  </g>))}
  <path d="M46 58L62 46" stroke={GOLD} strokeWidth="2" strokeDasharray="3 4" />
  <circle cx="66" cy="43" r="5" fill={INK} />
  <rect x="30" y="60" width="38" height="7" rx="3.5" fill={INK} />
</Frame>
