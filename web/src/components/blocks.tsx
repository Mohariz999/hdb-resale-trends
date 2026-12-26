/** Three slab blocks with corridors and painted block numbers. Decorative. */
function Block({ x, y, floors, width, number }: { x: number; y: number; floors: number; width: number; number: string }) {
  const height = floors * 15 + 16;
  const side = 46;
  return (
    <g transform={`translate(${x} ${y - height})`}>
      <rect width={width} height={height} fill="var(--wall)" />
      <rect x={width} width={side} height={height} fill="var(--wall-shade)" />
      <rect x={width * 0.42} y={-10} width={30} height={height + 10} fill="var(--brick)" />
      {Array.from({ length: floors }, (_, i) => (
        <rect key={i} y={8 + i * 15} width={width} height={6} fill="var(--corridor)" opacity={0.82} />
      ))}
      <rect x={width * 0.42} y={-10} width={30} height={height + 10} fill="var(--brick)" />
      {Array.from({ length: Math.floor(floors / 2) }, (_, i) => (
        <rect key={i} x={width * 0.42 + 11} y={4 + i * 30} width={8} height={12} fill="var(--wall)" opacity={0.75} />
      ))}
      {/* void deck */}
      <rect y={height - 14} width={width} height={14} fill="var(--corridor)" />
      {Array.from({ length: Math.floor(width / 26) }, (_, i) => (
        <rect key={i} x={i * 26 + 8} y={height - 14} width={6} height={14} fill="var(--wall-shade)" />
      ))}
      <text x={width + side / 2} y={34} textAnchor="middle" fontSize={22} fontWeight={800} fill="var(--brick)">
        {number}
      </text>
    </g>
  );
}

export function Blocks({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 520 250" className={className} aria-hidden="true">
      <Block x={300} y={250} floors={14} width={150} number="88" />
      <Block x={10} y={250} floors={10} width={170} number="214" />
      <Block x={170} y={250} floors={6} width={190} number="7A" />
    </svg>
  );
}
