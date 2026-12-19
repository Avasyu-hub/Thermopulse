interface Props {
  warnings: string[];
}

/** Shows engine safety warnings exactly as written — never reworded. */
export default function SafetyPanel({ warnings }: Props) {
  if (warnings.length === 0) return null;
  return (
    <div className="safety-panel">
      {warnings.map((w, i) => (
        <p key={i}>{w}</p>
      ))}
    </div>
  );
}
