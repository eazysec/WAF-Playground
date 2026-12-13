import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowLeft, ChevronLeft, ChevronRight, Clock3, Crosshair, FileSearch, Globe2, Maximize, Minimize,
  Network, Pause, Play, RotateCcw, Shield, SkipBack, SkipForward, Waves, Workflow, X
} from 'lucide-react'
import { projectJourney, safeExcerpt, studioCases, type EventId, type Lane, type Locale, type ScenarioId, type StudioCase } from '@/lib/studioJourney'
import { StudioInspector, type InspectorTab } from '@/components/studio/StudioInspector'
import { StudioTopology } from '@/components/studio/StudioTopology'
import { StudioCausal, StudioTimeline, type TimelineView } from '@/components/studio/StudioTimeline'
import { eventTone, gradeText, labels, receiptText, shortEventLabel, verdict } from '@/components/studio/studioText'
import './InvestigationStudio.css'

const navigation = [
  ['investigation', Crosshair], ['topology', Network], ['causal', Workflow], ['timeline', Clock3], ['evidence', FileSearch],
] as const
const scenarios = ['blocked', 'detected', 'allowed', 'unknown'] as const
const phases = ['blocked', 'afterForward', 'onResponse', 'phaseUnknown'] as const
const lanesToTab: Record<Lane, InspectorTab> = { runner: 'request', waf: 'waf', target: 'confidence' }
type View = typeof navigation[number][0]

function useReducedMotion() {
  const [reduce, setReduce] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {
    const query = window.matchMedia('(prefers-reduced-motion: reduce)')
    const update = () => setReduce(query.matches)
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])
  return reduce
}

export default function InvestigationStudio() {
  const [locale, setLocale] = useState<Locale>('fr')
  const [scenario, setScenario] = useState<ScenarioId>('blocked')
  const [view, setView] = useState<View>('investigation')
  const [tab, setTab] = useState<InspectorTab>('request')
  const [laneView, setLaneView] = useState<TimelineView>('lanes')
  const [selected, setSelected] = useState<Lane | null>(null)
  const [step, setStep] = useState<number | null>(null)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [disableMotion, setDisableMotion] = useState(false)
  const [fullscreen, setFullscreen] = useState(false)
  const [fullscreenMessage, setFullscreenMessage] = useState(false)
  const studioRef = useRef<HTMLDivElement>(null)
  const fullscreenButton = useRef<HTMLButtonElement>(null)
  const reducedMotion = useReducedMotion()
  const trace: StudioCase = studioCases[scenario]
  const count = trace.events.length
  const current = step === null ? null : trace.events[step]?.id ?? null
  const projection = projectJourney(trace, current)
  const copy = labels[locale]
  const idx = locale === 'fr' ? 0 : 1
  const t = (fr: string, en: string) => locale === 'fr' ? fr : en
  const stepIndex = step ?? 0

  useEffect(() => {
    const previous = document.documentElement.lang
    document.documentElement.lang = locale
    return () => { document.documentElement.lang = previous }
  }, [locale])

  useEffect(() => {
    const active = studioRef.current
    const handle = () => {
      const wasFullscreen = active?.dataset.fullscreen === 'true'
      const next = document.fullscreenElement === active
      if (active) active.dataset.fullscreen = String(next)
      setFullscreen(next)
      if (wasFullscreen && !next) fullscreenButton.current?.focus()
    }
    document.addEventListener('fullscreenchange', handle)
    return () => document.removeEventListener('fullscreenchange', handle)
  }, [])

  useEffect(() => {
    if (!playing || step === null) return
    const timer = window.setTimeout(() => {
      if (step < count - 1) setStep(step + 1)
      if (step >= count - 2) setPlaying(false)
    }, 1120 / speed)
    return () => window.clearTimeout(timer)
  }, [playing, step, count, speed])

  const run = () => {
    if (playing) { setPlaying(false); return }
    if (step === null || step === count - 1) setStep(0)
    setSelected(null)
    setPlaying(true)
  }

  const seek = (next: number | null) => {
    setPlaying(false)
    setStep(next === null ? null : Math.max(0, Math.min(next, count - 1)))
    setSelected(null)
  }

  const chooseScenario = (next: ScenarioId) => {
    setScenario(next)
    seek(null)
    setSelected(null)
    setTab('request')
  }

  const selectLane = (lane: Lane) => {
    setSelected(lane)
    setTab(lanesToTab[lane])
  }

  const selectEvent = (id: EventId) => {
    const index = trace.events.findIndex(event => event.id === id)
    if (index < 0) return
    seek(index)
    setSelected(trace.events[index].lane)
    setTab(id === 'received' || id === 'response' || id === 'target-response' ? 'response' : 'evidence')
  }

  async function toggleFullscreen() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else if (studioRef.current?.requestFullscreen) await studioRef.current.requestFullscreen()
      else setFullscreenMessage(true)
    } catch { setFullscreenMessage(true) }
  }

  const currentRule = projection.rulesVisible ? trace.rules.find(rule => rule.role === 'contribution') : undefined
  const replayLane = current ? trace.events[stepIndex].lane : null
  const timeline = <StudioTimeline trace={trace} locale={locale} current={current} onSelect={selectEvent} view={laneView} setView={setLaneView}/>
  const topology = <StudioTopology trace={trace} projection={projection} current={current ?? undefined} locale={locale} selected={selected ?? replayLane} onSelect={selectLane} t={t}/>
  const branch = trace.events[stepIndex]
  const playbackSummary = step === null ? t('Vue d’ensemble', 'Overview') : branch.label[idx]
  const playLabel = playing ? 'Pause' : t('Lecture', 'Play')
  const phaseLabel = t('Phase de blocage', 'Blocking phase')

  return <div className="d5-studio" ref={studioRef} lang={locale} data-motion={disableMotion || reducedMotion ? 'off' : 'on'} data-verdict={trace.state} style={{ '--d5-step-ms': `${1120 / speed}ms` } as React.CSSProperties}>
    <a className="d5-skip" href="#d5-main">{t('Aller à l’investigation', 'Skip to investigation')}</a>
    <header className="d5-header">
      <Link to="/investigation" className="d5-brand" aria-label={t('Retour à RequestJourney', 'Back to RequestJourney')} title={t('Retour à RequestJourney', 'Back to RequestJourney')}>
        <div className="d5-brand-mark"><Shield size={33}/><Waves size={16}/></div>
        <div><strong>WAF Playground</strong><small>Cyber Investigation Studio</small></div>
      </Link>
      <nav className="d5-nav" aria-label={t('Vues du Studio', 'Studio views')}>{navigation.map(([id, Icon]) =>
        <button key={id} onClick={() => { setView(id); if (id === 'evidence') setTab('evidence') }} aria-current={view === id ? 'page' : undefined}><Icon size={19}/> {copy[id]}</button>)}</nav>
      <div className="d5-header-tools">
        <label className="d5-lang"><Globe2 size={16}/><span className="d5-sr">{t('Langue', 'Language')}</span>
          <select value={locale} onChange={event => setLocale(event.target.value === 'en' ? 'en' : 'fr')}><option value="fr">FR</option><option value="en">EN</option></select>
        </label>
        <button className="d5-icon-button d5-motion" aria-pressed={disableMotion || reducedMotion} disabled={reducedMotion} aria-label={t('Réduire les animations', 'Reduce animations')} title={t('Réduire les animations', 'Reduce animations')} onClick={() => setDisableMotion(value => !value)}><Waves size={18}/></button>
        <Link className="d5-icon-button d5-back" to="/investigation" aria-label={t('Retour à RequestJourney', 'Back to RequestJourney')} title={t('Retour à RequestJourney', 'Back to RequestJourney')}><ArrowLeft size={18}/></Link>
      </div>
    </header>

    <div className="d5-context">
      <div className="d5-kpis" role="group" aria-label={t('Résumé de la trace', 'Trace summary')}>
        <div><span>{t('État', 'State')}</span><strong className="d5-kpi-status" data-status={projection.decision === null ? 'future' : trace.state}><Shield size={14}/>{verdict(trace, projection, locale)}</strong></div>
        <div className="d5-kpi-request"><span>{copy.request}</span><strong><b>{trace.request.method}</b> <code>{safeExcerpt(trace.request.path, 45)}</code></strong></div>
        <div><span>{copy.rule}</span><strong className="d5-kpi-rule">{currentRule ? currentRule.id : '—'}</strong></div>
        <div><span>{copy.score}</span><strong>{projection.scoreVisible && trace.score ? `${trace.score.total} / ${trace.score.threshold}` : '—'}</strong></div>
        <div><span>{copy.response}</span><strong>{projection.responseStatus == null ? '—' : `HTTP ${projection.responseStatus}`}</strong></div>
        <div><span>{t('Cible', 'Target')}</span><strong>{projection.targetReceipt === 'not-reached' && <X size={14}/>} {receiptText(trace, projection, locale)}{projection.targetReceipt === 'not-reached' && ` (${gradeText(trace.target.receipt.evidence.grade, locale).toLowerCase()})`}</strong></div>
      </div>
      <div className="d5-context-step">
        <span>{step === null ? t('Vue d’ensemble', 'Overview') : `${t('Étape', 'Step')} ${step + 1} / ${count}`}</span>
        <button className="d5-icon-button" aria-label={t('Étape précédente en haut', 'Previous step in toolbar')} onClick={() => seek(stepIndex - 1)} disabled={stepIndex <= 0}><ChevronLeft size={17}/></button>
        <button className="d5-icon-button" aria-label={t('Étape suivante en haut', 'Next step in toolbar')} onClick={() => seek(step === null ? 0 : step + 1)} disabled={step === count - 1}><ChevronRight size={17}/></button>
      </div>
    </div>

    <main id="d5-main" className="d5-workspace" data-view={view} tabIndex={-1}>
      <div className="d5-primary">
        <div className="d5-demo">
          <h1 className="d5-sr">Cyber Investigation Studio</h1>
          <span className="d5-simulation"><span/> {copy.simulated}</span>
          <div className="d5-scenarios" role="group" aria-label={t('Scénarios simulés', 'Simulated scenarios')}>{scenarios.map(id =>
            <button key={id} data-scenario={id} aria-pressed={trace.state === id} onClick={() => chooseScenario(id)}>{copy.state[id]}</button>)}</div>
          {trace.state === 'blocked' && <label className="d5-phase"><span className="d5-sr">{phaseLabel}</span><select value={scenario} onChange={event => chooseScenario(event.target.value as ScenarioId)}>
            {phases.map(id => <option key={id} value={id}>{studioCases[id].title[idx]}</option>)}
          </select></label>}
        </div>
        {view === 'investigation' && <>{topology}{timeline}</>}
        {view === 'topology' && topology}
        {view === 'causal' && <StudioCausal trace={trace} locale={locale} current={current} onSelect={selectEvent}/>}
        {view === 'timeline' && timeline}
        {view === 'evidence' && <StudioTimeline trace={trace} locale={locale} current={current} onSelect={selectEvent} view="journal" setView={next => { setLaneView(next); setView('timeline') }}/>}
      </div>
      <StudioInspector trace={trace} projection={projection} current={current} locale={locale} tab={tab} setTab={setTab} standalone={view === 'evidence'}/>
    </main>

    <footer className="d5-replay" aria-label={t('Rejeu visuel', 'Visual replay')} onKeyDown={event => {
      if (event.ctrlKey || event.metaKey || event.altKey || (event.target as HTMLElement).tagName === 'SELECT') return
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight' || event.key === 'Home' || event.key === 'End') {
        event.preventDefault()
        seek(event.key === 'Home' ? 0 : event.key === 'End' ? count - 1 : stepIndex + (event.key === 'ArrowRight' ? 1 : -1))
      }
    }}>
      <div className="d5-replay-controls">
        <button className="d5-icon-button" onClick={() => seek(0)} aria-label={t('Redémarrer', 'Restart')} title={t('Redémarrer', 'Restart')}><RotateCcw size={17}/></button>
        <button className="d5-icon-button" onClick={() => seek(stepIndex - 1)} disabled={stepIndex <= 0} aria-label={t('Étape précédente', 'Previous step')} title={t('Étape précédente', 'Previous step')}><SkipBack size={17}/></button>
        <button className="d5-icon-button d5-play" onClick={run} aria-label={playLabel} title={playLabel}>{playing ? <Pause size={21} fill="currentColor"/> : <Play size={21} fill="currentColor"/>}</button>
        <button className="d5-icon-button" onClick={() => seek(step === null ? 0 : step + 1)} disabled={step === count - 1} aria-label={t('Étape suivante', 'Next step')} title={t('Étape suivante', 'Next step')}><SkipForward size={17}/></button>
      </div>
      <div className="d5-replay-track" style={{ '--d5-progress': `${100 * stepIndex / (count - 1)}%`, '--d5-steps': count } as React.CSSProperties}>
        <div className="d5-progress-line" aria-hidden="true"/>
        <div className="d5-replay-markers">{trace.events.map((event, i) => {
          const state = step === null ? 'overview' : i === step ? 'current' : i < step ? 'past' : 'future'
          return <button key={event.id} data-status={state} data-tone={eventTone(event.id)} aria-current={state === 'current' ? 'step' : undefined}
            aria-label={`${i + 1}. ${event.label[idx]}`} title={event.label[idx]} onClick={() => selectEvent(event.id)}><i/><span><b>{i + 1}</b>{shortEventLabel(event.id, locale)}</span></button>
        })}</div>
        <p className="d5-compact-step" aria-hidden="true">{playbackSummary}</p>
        <p className="d5-sr" role="status">{`${step === null ? '' : `${step + 1} / ${count} · `}${playbackSummary}`}</p>
      </div>
      <div className="d5-replay-options">
        <label className="d5-speed"><span>{t('Vitesse', 'Speed')}</span><select value={speed} onChange={event => setSpeed(Number(event.target.value))}>
          {[.5, 1, 2, 4].map(rate => <option key={rate} value={rate}>{rate}×</option>)}
        </select></label>
        <button className="d5-icon-button" ref={fullscreenButton} onClick={() => { void toggleFullscreen() }} aria-label={fullscreen ? t('Quitter le plein écran', 'Exit fullscreen') : t('Plein écran', 'Fullscreen')} title={t('Plein écran', 'Fullscreen')}>{fullscreen ? <Minimize size={19}/> : <Maximize size={19}/>}</button>
        {fullscreenMessage && <span className="d5-fullscreen-message" role="status">{t('Plein écran indisponible', 'Fullscreen unavailable')}</span>}
      </div>
    </footer>
  </div>
}
