import { PASSWORD_RULES } from "../api";

export default function PasswordChecklist({ value }: { value: string }) {
  return (
    <ul className="rules" aria-label="Password requirements">
      {PASSWORD_RULES.map(([label, test]) => (
        <li key={label} className={test(value) ? "ok" : ""}>{test(value) ? "✓" : "○"} {label}</li>
      ))}
    </ul>
  );
}
