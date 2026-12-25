/** Traduit la valeur data_completeness pour l'affichage (évite le mélange de langues). */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function formatCompleteness(value: string, t: (key: string, opts?: any) => string): string {
  if (value === 'complete') return t('reports.completeness_complete', { defaultValue: 'Complète', ns: 'ui' })
  if (value === 'partial') return t('reports.completeness_partial', { defaultValue: 'Partielle', ns: 'ui' })
  return value
}
