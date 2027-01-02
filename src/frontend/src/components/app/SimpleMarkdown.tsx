// src/frontend/src/components/app/SimpleMarkdown.tsx
// Renderer Markdown minimal hors ligne — aucune dépendance externe.
// Handles : headings H1-H3, code blocks, lists, tables, paragraphs, inline bold/code/links.
// Sécurisé : pas de dangerouslySetInnerHTML. Images externes bloquées (alt text uniquement).

import type { ReactNode } from 'react'

// ── Inline renderer ──────────────────────────────────────────────────────────

function renderInline(text: string): ReactNode[] {
  const parts: ReactNode[] = []
  let remaining = text
  let key = 0

  while (remaining.length > 0) {
    // Bold **text**
    const boldM = remaining.match(/\*\*(.+?)\*\*/)
    // Inline code `text`
    const codeM = remaining.match(/`([^`]+)`/)
    // Link [text](url) — URL externe : target=_blank, interne : normal
    const linkM = remaining.match(/\[([^\]]+)\]\(([^)]+)\)/)
    // Italic *text* (single) — après bold pour éviter collision
    const italicM = remaining.match(/(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)/)

    // Trouver le premier match
    const matches = [
      boldM && { type: 'bold' as const, m: boldM },
      codeM && { type: 'code' as const, m: codeM },
      linkM && { type: 'link' as const, m: linkM },
      italicM && { type: 'italic' as const, m: italicM },
    ].filter(Boolean) as { type: string; m: RegExpMatchArray }[]

    if (matches.length === 0) {
      parts.push(remaining)
      break
    }

    const first = matches.reduce((a, b) => (a.m.index! <= b.m.index! ? a : b))
    const { type, m } = first

    if (m.index! > 0) {
      parts.push(remaining.slice(0, m.index))
    }

    if (type === 'bold') {
      parts.push(<strong key={key++}>{m[1]}</strong>)
    } else if (type === 'code') {
      parts.push(
        <code key={key++} className="bg-[var(--color-bg-elevated)] px-1 rounded text-xs font-mono">
          {m[1]}
        </code>
      )
    } else if (type === 'link') {
      const href = m[2]
      const isExternal = /^https?:\/\//i.test(href)
      parts.push(
        <a
          key={key++}
          href={href}
          className="text-[var(--color-accent)] underline"
          {...(isExternal ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
        >
          {m[1]}
        </a>
      )
    } else if (type === 'italic') {
      parts.push(<em key={key++}>{m[1]}</em>)
    }

    remaining = remaining.slice(m.index! + m[0].length)
  }

  return parts
}

// ── Block renderer ───────────────────────────────────────────────────────────

interface Block {
  type: 'h1' | 'h2' | 'h3' | 'h4' | 'codeblock' | 'list' | 'table' | 'hr' | 'blockquote' | 'p'
  content: string
  items?: string[]
  lang?: string
  headers?: string[]
  rows?: string[][]
  innerBlocks?: Block[]
}

function parseBlocks(md: string): Block[] {
  const lines = md.split('\n')
  const blocks: Block[] = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i]

    // Heading (H4+ before H3 to avoid prefix collision)
    if (line.startsWith('#### ')) {
      blocks.push({ type: 'h4', content: line.slice(5).trim() })
      i++
      continue
    }
    if (line.startsWith('### ')) {
      blocks.push({ type: 'h3', content: line.slice(4).trim() })
      i++
      continue
    }
    if (line.startsWith('## ')) {
      blocks.push({ type: 'h2', content: line.slice(3).trim() })
      i++
      continue
    }
    if (line.startsWith('# ')) {
      blocks.push({ type: 'h1', content: line.slice(2).trim() })
      i++
      continue
    }

    // Code block
    if (line.startsWith('```')) {
      const lang = line.slice(3).trim()
      const codeLines: string[] = []
      i++
      while (i < lines.length && !lines[i].startsWith('```')) {
        codeLines.push(lines[i])
        i++
      }
      blocks.push({ type: 'codeblock', content: codeLines.join('\n'), lang })
      i++ // skip closing ```
      continue
    }

    // Table : ligne qui commence et finit par |
    if (/^\|.+\|$/.test(line.trim())) {
      const tableLines: string[] = []
      while (i < lines.length && /^\|.+\|$/.test(lines[i].trim())) {
        tableLines.push(lines[i])
        i++
      }
      const parseRow = (row: string) =>
        row.split('|').slice(1, -1).map((cell) => cell.trim())
      const isSeparator = (row: string) => /^\|[\s|:-]+\|$/.test(row.trim())
      const [headerLine, ...rest] = tableLines
      const dataLines = rest.filter((l) => !isSeparator(l))
      blocks.push({
        type: 'table',
        content: '',
        headers: parseRow(headerLine),
        rows: dataLines.map(parseRow),
      })
      continue
    }

    // Horizontal rule
    if (/^---+$/.test(line.trim()) || /^\*\*\*+$/.test(line.trim())) {
      blocks.push({ type: 'hr', content: '' })
      i++
      continue
    }

    // List
    if (/^[-*] /.test(line) || /^\d+\. /.test(line)) {
      const items: string[] = []
      while (i < lines.length && (/^[-*] /.test(lines[i]) || /^\d+\. /.test(lines[i]))) {
        items.push(lines[i].replace(/^[-*] /, '').replace(/^\d+\. /, ''))
        i++
      }
      blocks.push({ type: 'list', content: '', items })
      continue
    }

    // Blockquote — accumule les lignes "> " et ">" ;
    // les lignes ">   " (continuation d'item de liste) sont rattachées à la ligne précédente.
    if (line.startsWith('> ') || line === '>') {
      const innerLines: string[] = []
      while (i < lines.length && lines[i].startsWith('>')) {
        const l = lines[i]
        if (l.startsWith('>   ')) {
          // Continuation indentée : rattacher à la dernière ligne inner
          if (innerLines.length > 0) {
            innerLines[innerLines.length - 1] += ' ' + l.slice(4)
          } else {
            innerLines.push(l.slice(4))
          }
        } else if (l.startsWith('> ')) {
          innerLines.push(l.slice(2))
        } else {
          // Ligne ">" seule → séparateur de paragraphe interne
          innerLines.push('')
        }
        i++
      }
      blocks.push({
        type: 'blockquote',
        content: '',
        innerBlocks: parseBlocks(innerLines.join('\n')),
      })
      continue
    }

    // Empty line — skip
    if (line.trim() === '') {
      i++
      continue
    }

    // Paragraph : accumulate consecutive non-special lines
    const paraLines: string[] = []
    while (
      i < lines.length &&
      lines[i].trim() !== '' &&
      !lines[i].startsWith('#') &&
      !lines[i].startsWith('```') &&
      !lines[i].startsWith('> ') &&
      lines[i] !== '>' &&
      !/^[-*] /.test(lines[i]) &&
      !/^\d+\. /.test(lines[i]) &&
      !/^---+$/.test(lines[i].trim()) &&
      !/^\|.+\|$/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i])
      i++
    }
    if (paraLines.length > 0) {
      blocks.push({ type: 'p', content: paraLines.join(' ') })
    } else {
      // Fallback : ligne non reconnue (ex. H5+, blockquote) — avancer pour éviter la boucle infinie
      i++
    }
  }

  return blocks
}

// ── Block renderer ────────────────────────────────────────────────────────────

function renderBlock(block: Block, idx: number): ReactNode {
  switch (block.type) {
    case 'h1':
      return (
        <h1 key={idx} className="text-lg font-bold text-[var(--color-text-primary)] mt-4 mb-2 first:mt-0">
          {renderInline(block.content)}
        </h1>
      )
    case 'h2':
      return (
        <h2 key={idx} className="text-base font-semibold text-[var(--color-text-primary)] mt-4 mb-2">
          {renderInline(block.content)}
        </h2>
      )
    case 'h3':
      return (
        <h3 key={idx} className="text-sm font-semibold text-[var(--color-text-primary)] mt-3 mb-1">
          {renderInline(block.content)}
        </h3>
      )
    case 'h4':
      return (
        <h4 key={idx} className="text-xs font-semibold text-[var(--color-text-primary)] mt-2 mb-1">
          {renderInline(block.content)}
        </h4>
      )
    case 'codeblock':
      return (
        <pre key={idx} className="bg-[var(--color-bg-elevated)] rounded p-3 overflow-x-auto text-xs font-mono my-2 text-[var(--color-text-primary)]">
          <code>{block.content}</code>
        </pre>
      )
    case 'list':
      return (
        <ul key={idx} className="list-disc list-inside space-y-1 my-2 text-sm text-[var(--color-text-primary)]">
          {(block.items ?? []).map((item, j) => (
            <li key={j}>{renderInline(item)}</li>
          ))}
        </ul>
      )
    case 'table':
      return (
        <div key={idx} className="overflow-x-auto my-3">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr>
                {(block.headers ?? []).map((h, j) => (
                  <th
                    key={j}
                    className="text-left px-3 py-1.5 font-semibold text-[var(--color-text-primary)] bg-[var(--color-bg-elevated)] border border-[var(--color-border)]"
                  >
                    {renderInline(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(block.rows ?? []).map((row, r) => (
                <tr key={r} className="even:bg-[var(--color-bg-elevated)]">
                  {row.map((cell, j) => (
                    <td
                      key={j}
                      className="px-3 py-1.5 text-[var(--color-text-secondary)] border border-[var(--color-border)]"
                    >
                      {renderInline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )
    case 'hr':
      return <hr key={idx} className="border-[var(--color-border)] my-3" />
    case 'blockquote':
      return (
        <blockquote key={idx} className="border-l-2 border-[var(--color-border)] pl-4 my-2 text-sm text-[var(--color-text-secondary)] italic">
          {(block.innerBlocks ?? []).map((b, j) => renderBlock(b, j))}
        </blockquote>
      )
    case 'p':
      return (
        <p key={idx} className="text-sm text-[var(--color-text-primary)] my-2 leading-relaxed">
          {renderInline(block.content)}
        </p>
      )
    default:
      return null
  }
}

// ── Component ────────────────────────────────────────────────────────────────

interface Props {
  content: string
  className?: string
}

export function SimpleMarkdown({ content, className }: Props) {
  const blocks = parseBlocks(content)
  return (
    <div className={className}>
      {blocks.map((block, idx) => renderBlock(block, idx))}
    </div>
  )
}
