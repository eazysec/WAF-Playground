// Stub ReactECharts pour l'environnement jsdom (vitest).
// Le composant réel utilise ECharts (SVG/Canvas) non supporté par jsdom.
// Les tests vérifient la table sr-only, pas le graphique ECharts.
import React from 'react'
export default function ReactECharts({ style, 'aria-hidden': _ah, ...rest }: Record<string, unknown> & { style?: React.CSSProperties }) {
  return <div data-testid="echarts-chart-mock" style={style} />
}
