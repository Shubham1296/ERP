/** Brand mark: an obsidian facet split by a purple light line. Drawn, not a glyph. */
export default function Logo({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true" className="logo">
      <path d="M12 1.5 21.5 7v10L12 22.5 2.5 17V7L12 1.5Z" pathLength="1" className="logo-body" strokeWidth="1.25" strokeLinejoin="round" />
      <path d="M12 1.5v21M2.5 7 12 12l9.5-5" pathLength="1" className="logo-line" strokeWidth="1.25" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}
