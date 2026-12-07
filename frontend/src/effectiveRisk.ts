/**
 * Unique text to explain the difference between configured and effective risk.
 *
 * Promotion reduction is not saved in `config.json`: screen shows
 * the configured value and the motor uses another. Without this phrase, the form
 * seems to say that you risk 1% when in fact you risk 0.25%.
 */
function asNumber(value: number | string): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  // `Number("")` is 0: an empty field is not “zero risk”, it is data that
  // still can't be compared. Without this, the note would make up 0%.
  const text = value.trim();
  if (text === "") return null;
  const parsed = Number(text.replace(",", "."));
  return Number.isFinite(parsed) ? parsed : null;
}

function shown(value: number): string {
  return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export function effectiveRiskNote(
  configured: number | string,
  effective: number | null | undefined,
): string | null {
  const configuredValue = asNumber(configured);
  const effectiveValue =
    effective === null || effective === undefined ? null : asNumber(effective);
  if (configuredValue === null || effectiveValue === null) return null;
  if (Math.abs(configuredValue - effectiveValue) <= 0.001) return null;
  return (
    `Promotion is not approved: the engine uses ${shown(effectiveValue)} % effective, ` +
    `not the ${shown(configuredValue)} % configured.`
  );
}