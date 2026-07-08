// The Ship's identity — a skull-and-bones mark, drawn as inline SVG so it
// inherits theme colors and scales crisply.
export function SkullMark({ size = 30 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="The Ship"
    >
      {/* crossbones */}
      <g stroke="var(--bone-dim)" strokeWidth="3.2" strokeLinecap="round">
        <line x1="14" y1="44" x2="50" y2="60" />
        <line x1="50" y1="44" x2="14" y2="60" />
      </g>
      <g fill="var(--bone-dim)">
        <circle cx="13" cy="43" r="4.4" />
        <circle cx="13" cy="61" r="4.4" />
        <circle cx="51" cy="43" r="4.4" />
        <circle cx="51" cy="61" r="4.4" />
      </g>
      {/* skull */}
      <path
        d="M32 6c-12 0-20 8-20 20 0 6 3 11 6 14v6c0 2 2 4 4 4h20c2 0 4-2 4-4v-6c3-3 6-8 6-14 0-12-8-20-20-20z"
        fill="var(--bone)"
      />
      <circle cx="24" cy="27" r="5.5" fill="var(--abyss)" />
      <circle cx="40" cy="27" r="5.5" fill="var(--abyss)" />
      {/* a glint of gold in the eye — the Captain */}
      <circle cx="25.5" cy="25.5" r="1.6" fill="var(--gold-bright)" />
      <path d="M32 34l-3 7h6l-3-7z" fill="var(--abyss)" />
      <g stroke="var(--abyss)" strokeWidth="1.6">
        <line x1="27" y1="46" x2="27" y2="52" />
        <line x1="32" y1="46" x2="32" y2="53" />
        <line x1="37" y1="46" x2="37" y2="52" />
      </g>
    </svg>
  );
}
