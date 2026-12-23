// src/frontend/src/components/app/GridLayout.tsx
// Wrapper responsive : 2 colonnes sur md+, 1 colonne sur mobile.
// Chaque cellule a min-w-0 pour éviter les overflows.

import type { ReactNode } from 'react'

interface GridLayoutProps {
  children: ReactNode
  cols?: 'two' | 'three' | 'asymLeft' | 'asymRight'
  className?: string
}

// cols='two'       → 2 colonnes égales à partir de md
// cols='three'     → 3 colonnes égales à partir de lg
// cols='asymLeft'  → 2fr / 1fr à partir de lg (contenu principal à gauche)
// cols='asymRight' → 1fr / 2fr à partir de lg (contenu principal à droite)

const colsClass: Record<NonNullable<GridLayoutProps['cols']>, string> = {
  two:       'grid gap-5 md:grid-cols-2',
  three:     'grid gap-5 lg:grid-cols-3',
  asymLeft:  'grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]',
  asymRight: 'grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]',
}

export function GridLayout({ children, cols = 'two', className = '' }: GridLayoutProps) {
  return (
    <div className={`${colsClass[cols]} ${className} [&>*]:min-w-0`}>
      {children}
    </div>
  )
}
