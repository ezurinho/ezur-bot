/** Edad legible de un rechazo, en ASCII y sin inventar nada.
 *
 * La entrada mas nueva del libro ya trae su marca de tiempo; este helper la
 * convierte en minutos, horas o dias. Una marca ilegible, ausente o muy en el
 * futuro no tiene edad: el aviso muestra la puerta sola.
 */
export function rejectionAge(
  ts: string | null | undefined,
  now = Date.now(),
): string | null {
  if (!ts) return null;
  const at = Date.parse(ts);
  if (Number.isNaN(at)) return null;
  if (at - now > 60_000) return null;
  const seconds = Math.max(0, Math.round((now - at) / 1000));
  if (seconds < 60) return "<1m";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h`;
  return `${Math.round(hours / 24)}d`;
}
