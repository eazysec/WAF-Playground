/** Traduit la valeur data_completeness pour l'affichage (évite le mélange de langues). */
export function formatCompleteness(
  value: string,
  t: (key: string, opts?: object) => string,
): string {
  if (value === 'complete') return t('reports.completeness_complete', { defaultValue: 'Complète', ns: 'ui' })
  if (value === 'partial') return t('reports.completeness_partial', { defaultValue: 'Partielle', ns: 'ui' })
  return value
}
