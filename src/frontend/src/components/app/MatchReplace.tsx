// src/frontend/src/components/app/MatchReplace.tsx — LOT-13 (D-60)
// Règles de transformation appliquées avant chaque shot sortant.
// Stockage : localStorage clé 'waf-playground.match-replace-rules'.
// Max 20 règles. Frontend uniquement — le backend reçoit le contenu déjà transformé.

import { useState, useCallback } from 'react'
import { useTranslation } from 'react-i18next'

const STORAGE_KEY = 'waf-playground.match-replace-rules'
const MAX_RULES = 20

export type MrScope = 'path' | 'body' | 'all'

export interface MrRule {
  id: string
  enabled: boolean
  scope: MrScope
  match: string    // string littérale ou /regex/flags
  replace: string
  description: string
}

function newRule(): MrRule {
  return {
    id: crypto.randomUUID(),
    enabled: true,
    scope: 'all',
    match: '',
    replace: '',
    description: '',
  }
}

function loadRules(): MrRule[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    return JSON.parse(raw) as MrRule[]
  } catch {
    return []
  }
}

function saveRules(rules: MrRule[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(rules))
}

/** Applique toutes les règles actives à une chaîne selon le scope. */
export function applyRules(value: string, rules: MrRule[], scope: 'path' | 'body'): string {
  let result = value
  for (const rule of rules) {
    if (!rule.enabled) continue
    if (rule.scope !== scope && rule.scope !== 'all') continue
    if (!rule.match) continue
    try {
      if (rule.match.startsWith('/')) {
        // Regex mode : /pattern/flags
        const lastSlash = rule.match.lastIndexOf('/')
        const pattern = lastSlash > 0 ? rule.match.slice(1, lastSlash) : rule.match.slice(1)
        const flags = lastSlash > 0 ? rule.match.slice(lastSlash + 1) : 'g'
        const re = new RegExp(pattern, flags.includes('g') ? flags : flags + 'g')
        result = result.replace(re, rule.replace)
      } else {
        // String littérale : remplacement global
        result = result.split(rule.match).join(rule.replace)
      }
    } catch {
      // Regex invalide → règle ignorée
    }
  }
  return result
}

/** Hook : retourne les règles et les fonctions de modification. */
export function useMatchReplace() {
  const [rules, setRules] = useState<MrRule[]>(loadRules)

  const updateRules = useCallback((next: MrRule[]) => {
    setRules(next)
    saveRules(next)
  }, [])

  return { rules, updateRules }
}

// ── Composant UI ──────────────────────────────────────────────────────────────

interface MatchReplaceProps {
  rules: MrRule[]
  onRulesChange: (rules: MrRule[]) => void
}

export function MatchReplace({ rules, onRulesChange }: MatchReplaceProps) {
  const { t } = useTranslation('ui')
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<MrRule | null>(null)
  const [editForm, setEditForm] = useState<MrRule>(newRule())

  const activeCount = rules.filter(r => r.enabled).length

  function handleToggleRule(id: string) {
    onRulesChange(rules.map(r => r.id === id ? { ...r, enabled: !r.enabled } : r))
  }

  function handleDelete(id: string) {
    onRulesChange(rules.filter(r => r.id !== id))
  }

  function handleEditStart(rule: MrRule) {
    setEditForm({ ...rule })
    setEditing(rule)
  }

  function handleEditSave() {
    if (!editForm.match) return
    if (editing && editing.id !== '__new__') {
      onRulesChange(rules.map(r => r.id === editing.id ? editForm : r))
    } else {
      onRulesChange([...rules, { ...editForm, id: crypto.randomUUID() }])
    }
    setEditing(null)
    setEditForm(newRule())
  }

  function handleAddNew() {
    setEditForm(newRule())
    setEditing({ id: '__new__' } as MrRule)
  }

  const isModal = editing !== null

  return (
    <div className="rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)]" data-testid="match-replace-panel">
      {/* En-tête repliable */}
      <button
        type="button"
        className="w-full flex items-center justify-between px-3 py-2 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)] transition-colors"
        onClick={() => setOpen(v => !v)}
        aria-expanded={open}
        data-testid="mr-toggle"
      >
        <span>{t('match_replace.title')}</span>
        <span className="flex items-center gap-2">
          {activeCount > 0 && (
            <span
              className="rounded-full bg-[var(--color-accent)] text-white text-[10px] px-1.5 py-0.5 font-semibold"
              data-testid="mr-active-count"
            >
              {activeCount}
            </span>
          )}
          <span className="text-[var(--color-text-secondary)]">{open ? '▲' : '▼'}</span>
        </span>
      </button>

      {open && (
        <div className="px-3 pb-3 space-y-2">
          {/* Liste des règles */}
          {rules.length === 0 && (
            <p className="text-xs text-[var(--color-text-secondary)] italic py-1">
              {t('match_replace.empty')}
            </p>
          )}
          {rules.map(rule => (
            <div
              key={rule.id}
              className={`flex items-start gap-2 rounded p-2 border text-xs ${rule.enabled ? 'border-[var(--color-border)]' : 'border-[var(--color-border)]/40 opacity-50'}`}
              data-testid={`mr-rule-${rule.id}`}
            >
              <input
                type="checkbox"
                checked={rule.enabled}
                onChange={() => handleToggleRule(rule.id)}
                className="mt-0.5 shrink-0"
                aria-label={t('match_replace.rule_toggle')}
                data-testid={`mr-toggle-${rule.id}`}
              />
              <div className="flex-1 min-w-0">
                <div className="font-mono text-[var(--color-text-primary)] truncate">
                  <span className="text-[var(--color-text-secondary)] mr-1">[{rule.scope}]</span>
                  <span className="text-yellow-400">{rule.match}</span>
                  <span className="text-[var(--color-text-secondary)] mx-1">→</span>
                  <span className="text-green-400">{rule.replace || '""'}</span>
                </div>
                {rule.description && (
                  <div className="text-[var(--color-text-secondary)] mt-0.5 truncate">{rule.description}</div>
                )}
              </div>
              <button
                type="button"
                className="shrink-0 text-[var(--color-text-secondary)] hover:text-[var(--color-accent)] text-xs"
                onClick={() => handleEditStart(rule)}
                aria-label={t('match_replace.rule_edit')}
                data-testid={`mr-edit-${rule.id}`}
              >
                ✎
              </button>
              <button
                type="button"
                className="shrink-0 text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)] text-xs"
                onClick={() => handleDelete(rule.id)}
                aria-label={t('match_replace.rule_delete')}
                data-testid={`mr-delete-${rule.id}`}
              >
                ✕
              </button>
            </div>
          ))}

          {/* Formulaire d'ajout / édition inline */}
          {isModal && (
            <div className="rounded border border-[var(--color-accent)]/40 bg-[var(--color-bg-elevated)] p-3 space-y-2 text-xs" data-testid="mr-edit-form">
              <div className="flex gap-2">
                <div className="flex-1">
                  <label className="block text-[var(--color-text-secondary)] mb-0.5">{t('match_replace.scope_label')}</label>
                  <select
                    value={editForm.scope}
                    onChange={e => setEditForm(f => ({ ...f, scope: e.target.value as MrScope }))}
                    className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-2 py-1 text-xs text-[var(--color-text-primary)] focus:outline-none"
                    data-testid="mr-scope-select"
                  >
                    <option value="all">all</option>
                    <option value="path">path</option>
                    <option value="body">body</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-[var(--color-text-secondary)] mb-0.5">{t('match_replace.match_label')}</label>
                <input
                  type="text"
                  value={editForm.match}
                  onChange={e => setEditForm(f => ({ ...f, match: e.target.value }))}
                  placeholder={t('match_replace.match_placeholder')}
                  className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-2 py-1 font-mono text-xs text-[var(--color-text-primary)] focus:outline-none"
                  data-testid="mr-match-input"
                />
              </div>
              <div>
                <label className="block text-[var(--color-text-secondary)] mb-0.5">{t('match_replace.replace_label')}</label>
                <input
                  type="text"
                  value={editForm.replace}
                  onChange={e => setEditForm(f => ({ ...f, replace: e.target.value }))}
                  placeholder={t('match_replace.replace_placeholder')}
                  className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-2 py-1 font-mono text-xs text-[var(--color-text-primary)] focus:outline-none"
                  data-testid="mr-replace-input"
                />
              </div>
              <div>
                <label className="block text-[var(--color-text-secondary)] mb-0.5">{t('match_replace.desc_label')}</label>
                <input
                  type="text"
                  value={editForm.description}
                  onChange={e => setEditForm(f => ({ ...f, description: e.target.value }))}
                  placeholder={t('match_replace.desc_placeholder')}
                  className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-2 py-1 text-xs text-[var(--color-text-primary)] focus:outline-none"
                  data-testid="mr-desc-input"
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={handleEditSave}
                  disabled={!editForm.match}
                  className="rounded bg-[var(--color-accent)] px-3 py-1 text-white text-xs font-medium disabled:opacity-40"
                  data-testid="mr-save-btn"
                >
                  {t('common.save')}
                </button>
                <button
                  type="button"
                  onClick={() => { setEditing(null); setEditForm(newRule()) }}
                  className="rounded border border-[var(--color-border)] px-3 py-1 text-xs text-[var(--color-text-secondary)]"
                  data-testid="mr-cancel-btn"
                >
                  {t('common.cancel')}
                </button>
              </div>
            </div>
          )}

          {/* Bouton Ajouter */}
          {!isModal && (
            <button
              type="button"
              onClick={handleAddNew}
              disabled={rules.length >= MAX_RULES}
              className="w-full rounded border border-dashed border-[var(--color-border)] py-1.5 text-xs text-[var(--color-text-secondary)] hover:border-[var(--color-accent)] hover:text-[var(--color-accent)] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              data-testid="mr-add-btn"
            >
              {rules.length >= MAX_RULES
                ? t('match_replace.max_reached', { max: MAX_RULES })
                : t('match_replace.add_rule')}
            </button>
          )}
        </div>
      )}
    </div>
  )
}
