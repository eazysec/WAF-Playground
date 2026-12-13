import { useId } from 'react'
import { ArrowDownLeft, Braces, CircleMinus, CircleHelp, Monitor, Server, Shield, ShieldAlert, X } from 'lucide-react'
import { safeExcerpt, type JourneyProjection, type Lane, type Locale, type StudioCase } from '@/lib/studioJourney'
import { labels, verdict, receiptText, gradeText } from './studioText'

type Translate = (fr: string, en: string) => string

function Laptop({ fill }: { fill: (id: string) => string }) {
  return <g transform="translate(103 88)">
    <path d="M1 106 86 66 158 103Q167 107 158 113L91 151Q85 154 78 151L1 120Q-12 114 1 106Z" fill="#0876cf" opacity=".2" />
    <path d="M0 105 85 66 160 102 160 110 86 150 0 116Z" fill="#042a57" stroke="#146dc9" />
    <path d="M0 105 85 67 160 102 86 142Z" fill={fill('blueDeck')} stroke="#39c6ff" strokeWidth="1.5" />
    <path d="M11 103 86 71 148 102 86 135Z" fill="none" stroke="#64d8ff" opacity=".4" />
    <path d="M24 37 96 5Q104 1 105 9L105 73 27 106 21 102 21 44Z" fill="#20375e" stroke="#6b94cc" strokeWidth="2" />
    <path d="M27 37 100 8Q104 6 104 11L104 73 27 105Z" fill={fill('shell')} stroke="#c6deff" strokeWidth="2.2" strokeLinejoin="round" />
    <path d="M32 43 99 15 99 69 32 97Z" fill={fill('screen')} stroke="#477dd4" />
    <path d="M37 45 93 23 93 38 37 61Z" fill="#61bffa" opacity=".09" />
    <path d="M43 58 51 60 43 68M57 64 69 59" fill="none" stroke="#6ee6ff" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" />
    <path d="M32 88 95 63" stroke="#205496" opacity=".65" />
    <path d="M26 104 104 72 140 92 141 98 62 132 26 111Z" fill="#415f92" stroke="#769aca" />
    <path d="M26 104 104 72 140 92 61 125Z" fill={fill('shell')} stroke="#b1d0f9" />
    <path d="M38 104 98 79 116 89 56 113Z" fill="#23395c" stroke="#7097cb" />
    <g fill="#88a9d8">{Array.from({ length: 4 }, (_, row) =>
      Array.from({ length: 9 }, (_, col) => {
        const x = 42 + col * 6.05 + row * 3.8
        const y = 103 - col * 2.52 + row * 2.1
        return <path key={row * 9 + col} d={`M${x} ${y}l4.7 -2 2.9 1.6 -4.7 2Z`} opacity={row === 3 ? .85 : .64} />
      }))}</g>
    <path d="M76 109 98 100 109 106 87 115Z" fill="#5778ad" stroke="#87a9d4" />
    <path d="M32 110 61 128 138 95" stroke="#c7defe" fill="none" opacity=".7" />
    <path d="M80 137l13-6" stroke="#a1edff" strokeLinecap="round" strokeWidth="1.7" />
  </g>
}

function WafAppliance({ fill }: { fill: (id: string) => string }) {
  return <g transform="translate(444 66)">
    <path d="M9 112 102 66 199 111Q207 117 200 124L106 174Q101 176 95 174L9 133Q-6 125 9 112Z" fill="var(--map-signal)" opacity=".15" />
    <path d="M8 117 102 72 199 116 199 123 103 173 8 130Z" fill="#39243c" stroke="var(--map-signal)" opacity=".8" />
    <path d="M8 117 102 72 199 116 103 162Z" fill={fill('wafDeck')} stroke="var(--map-signal)" strokeWidth="1.7" />
    <path d="M20 117 102 78 186 116 103 156Z" fill="none" stroke="var(--map-signal)" opacity=".55" />
    {[103, 87, 71, 55].map((y, i) => <g key={y} transform={`translate(22 ${y})`}>
      <path d="M0 0 76-36 154 0 78 37Z" fill={fill('top')} stroke="#7584b9" />
      <path d="M0 0 78 37 78 53 0 16Z" fill={fill('left')} stroke="#52658f" />
      <path d="M78 37 154 0 154 16 78 53Z" fill={fill('right')} stroke="#34466e" />
      <path d="M6 4 72 35M6 10l66 31" stroke="#7489b1" opacity=".26" />
      <path d="M83 39l66-32v5l-66 32Z" fill="#0b1630" opacity=".8" />
      <path d="M136 17l3-1.5m4-2 2-1" stroke="var(--map-signal)" strokeWidth="1.8" strokeLinecap="round" opacity={0.45 + i * 0.12} />
    </g>)}
    <path d="M51 34 99 11 145 33 98 57Z" fill={fill('top')} stroke="#8c9bd2" />
    <path d="M51 34 98 57 98 75 51 52Z" fill={fill('left')} stroke="#6978a2" />
    <path d="M98 57 145 33 145 51 98 75Z" fill={fill('right')} stroke="#596b96" />
    <path d="M59 34 99 15 136 33 98 53Z" fill="#374468" stroke="#6378a9" />
    {[0, 1, 2, 3].map(i => <path key={i} d={`M${66 + 7 * i} ${36 + 3.5 * i}l38-18`} stroke="#9eafe6" opacity=".35" />)}
    <path d="M103 69 174 32 174 111 103 148Z" fill={fill('face')} stroke="var(--map-signal)" strokeOpacity=".8" />
    <path d="M108 72 170 40 170 107 108 139Z" fill="none" stroke="#b9bbeb" opacity=".23" />
    <g transform="translate(120 58) skewY(-26)">
      <path d="M0 2Q16 3 26-4 35 1 44 2v14c0 14-9 24-22 30C9 40 0 30 0 16Z" fill="#060a19" stroke="#091228" strokeWidth="5" />
      <path d="M0 2Q16 3 23-4 34 1 44 2v14c0 14-9 24-22 30C9 40 0 30 0 16Z" fill={fill('shield')} stroke="var(--map-signal)" strokeWidth="2.8" />
      <path d="M6 7Q16 7 23 2 32 6 38 7v9c0 11-7 19-16 24C13 34 6 27 6 16Z" fill="none" stroke="#fbd1df" opacity=".33" />
      <path d="m13 19 6 6 12-14" fill="none" stroke="var(--map-signal)" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.6" />
    </g>
    <path d="M110 125l52-26M110 130l33-16" stroke="#8ea3d8" opacity=".40" />
  </g>
}

function ServerRack({ fill }: { fill: (id: string) => string }) {
  return <g transform="translate(865 86)">
    <path d="M-1 116 81 76 150 108 150 119 76 153-1 129Z" fill="#062c29" stroke="#2aa67e" />
    <path d="M-1 116 81 76 150 108 76 144Z" fill={fill('greenDeck')} stroke="#75e8b3" strokeWidth="1.4" />
    <path d="M10 115 79 83 136 109 76 137Z" fill="none" stroke="#8cf6c8" opacity=".45" />
    {[91, 73, 55, 37].map(y => <g key={y} transform={`translate(27 ${y})`}>
      <path d="M0 0 52-28 100-5 50 21Z" fill={fill('top')} stroke="#8296c0" />
      <path d="M0 0 50 21 50 41 0 19Z" fill={fill('left')} stroke="#506991" />
      <path d="M50 21 100-5 100 14 50 41Z" fill={fill('right')} stroke="#466287" />
      <path d="M5 7 43 23v4L5 11Z" fill="#0b172b" />
      <path d="M55 23l39-20v9L55 32Z" fill="#061a25" stroke="#3c5965" strokeWidth=".7" />
      <path d="M61 23l6-3v6l-6 3Z" fill="var(--target-led)" />
      <path d="M75 19l10-5m3-2 4-2" stroke="var(--target-led)" strokeWidth="1.3" strokeLinecap="round" />
    </g>)}
  </g>
}

function TopologyArt({ projection, current, title }: { projection: JourneyProjection; current?: string; title: string }) {
  const uid = useId()
  const ref = (id: string) => `url(#${uid}-${id})`
  const request = 'M215 149H464'
  const forwardPartial = projection.targetReceipt !== 'reached' && projection.forward === 'traversed'
  const onward = forwardPartial ? 'M615 149H752' : 'M615 149H889'
  const returnLeft = 'M467 244H270Q245 244 245 219V208Q245 193 225 193H213'
  const returnRight = 'M892 217H616'
  const travel = (path: string, state: string, kind: string, live: boolean) => <g className={`d5-channel ${kind} ${state}`}>
    <path d={path} className="track" />
    <path d={path} className="core" markerEnd={state === 'traversed' ? ref(kind === 'response' ? 'return-arrow' : 'req-arrow') : undefined} />
    {state === 'traversed' && <path d={path} className="direction" strokeDasharray="1 23" />}
    {state === 'traversed' && live && <path key={current} d={path} className="packet-motion" />}
  </g>
  const blocked = projection.forward === 'not-executed'
  return <svg className="d5-map-art" viewBox="0 0 1100 345" preserveAspectRatio="none" role="img" aria-label={title}>
    <defs>
      <linearGradient id={uid+'-shell'} x2=".28" y2="1"><stop stopColor="#e0ebfc"/><stop offset="1" stopColor="#7398d3"/></linearGradient>
      <linearGradient id={uid+'-screen'} x2="1" y2=".8"><stop stopColor="#071728"/><stop offset="1" stopColor="#164671"/></linearGradient>
      <linearGradient id={uid+'-blueDeck'} x2="0" y2="1"><stop stopColor="#162a66"/><stop offset="1" stopColor="#0057a2"/></linearGradient>
      <linearGradient id={uid+'-greenDeck'} x2="0" y2="1"><stop stopColor="#153d48"/><stop offset="1" stopColor="#0d6a53"/></linearGradient>
      <linearGradient id={uid+'-wafDeck'} x2="0" y2="1"><stop stopColor="#291d39"/><stop offset="1" stopColor="#703044"/></linearGradient>
      <linearGradient id={uid+'-top'} x2="1" y2=".8"><stop stopColor="#55678f"/><stop offset="1" stopColor="#252f57"/></linearGradient>
      <linearGradient id={uid+'-left'} x2="0" y2="1"><stop stopColor="#293d65"/><stop offset="1" stopColor="#101b33"/></linearGradient>
      <linearGradient id={uid+'-right'} x2="1" y2="1"><stop stopColor="#27304a"/><stop offset="1" stopColor="#0c172d"/></linearGradient>
      <linearGradient id={uid+'-face'} x2="1" y2="1"><stop stopColor="#293452"/><stop offset="1" stopColor="#151126"/></linearGradient>
      <linearGradient id={uid+'-shield'} x2="1" y2="1"><stop stopColor="#534260"/><stop offset="1" stopColor="#461b36"/></linearGradient>
      <pattern id={uid+'-grid'} width="47" height="21" patternUnits="userSpaceOnUse"><path d="m-23 10.5 47-21m-47 42 94-42m-47 42 47-21M0 0l47 21M-23 10.5l47 21m0-42 47 21" fill="none" stroke="#3d74a4" strokeOpacity=".16" strokeWidth=".65"/></pattern>
      <marker id={uid+'-req-arrow'} viewBox="0 0 11 10" refX="10" refY="5" markerWidth="12" markerHeight="11" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0 11 5 0 10 2 5Z" fill="#86e4ff"/></marker>
      <marker id={uid+'-return-arrow'} viewBox="0 0 11 10" refX="10" refY="5" markerWidth="12" markerHeight="11" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0 11 5 0 10 2 5Z" fill="var(--return-signal)"/></marker>
    </defs>
    <rect x="1" y="46" width="1098" height="298" fill={ref('grid')} opacity=".8" />
    <g className="d5-zones">
      <rect x="108" y="46" width="149" height="235" rx="14" fill="#0a2842" fillOpacity=".39" stroke="#24639a" strokeOpacity=".62" strokeDasharray="4 4"/>
      <rect x="420" y="24" width="259" height="292" rx="18" fill="var(--map-signal)" fillOpacity=".045" stroke="var(--map-signal)" strokeOpacity=".45" strokeDasharray="5 4"/>
      <rect x="853" y="46" width="156" height="235" rx="14" fill="#104232" fillOpacity=".30" stroke="#2c906b" strokeOpacity=".60" strokeDasharray="4 4"/>
    </g>
    {travel(request, projection.ingress, 'request', current === 'ingress')}
    {travel(onward, projection.forward, 'request', current === 'forward' || current === 'target-receipt')}
    {forwardPartial && travel('M765 149H889', projection.targetReceipt === null ? 'future' : 'unknown', 'request', false)}
    {projection.ingress === 'traversed' && [266, 306, 406, 440].map(x => <path key={x} d={`M${x - 6} 149h12m-5-3 5 3-5 3`} className="d5-wire-arrow"/>)}
    {projection.forward === 'traversed' && [642, 676, 714, ...(projection.targetReceipt === 'reached' ? [752, 790, 829, 863] : [])].map(x => <path key={x} d={`M${x - 6} 149h12m-5-3 5 3-5 3`} className="d5-wire-arrow"/>)}
    {projection.returnFrom && [280, 320, 398, 442].map(x => <path key={x} d={`M${x + 6} 244h-12m5-3-5 3 5 3`} className="d5-wire-arrow return"/>)}
    {travel(returnRight, projection.upstreamResponse, 'response', current === 'upstream-response' || current === 'target-response')}
    {projection.returnFrom && travel(returnLeft, 'traversed', 'response', current === 'response' || current === 'received')}
    <ellipse cx="187" cy="213" rx="103" ry="33" fill="#168eff" className="d5-device-glow"/>
    <ellipse cx="548" cy="218" rx="103" ry="39" fill="var(--map-signal)" className="d5-device-glow"/>
    <ellipse cx="938" cy="217" rx="98" ry="31" fill="#28c38d" className="d5-device-glow"/>
    <Laptop fill={ref} /><WafAppliance fill={ref} /><ServerRack fill={ref} />
    {['transform', 'rules', 'score', 'decide', 'upstream-response'].includes(current ?? '') && <g className="d5-inspection-ring" fill="none" stroke="var(--map-signal)">
      <ellipse cx="546" cy="210" rx="113" ry="33" strokeWidth="2" strokeDasharray="5 6" />
      <ellipse cx="546" cy="210" rx="120" ry="39" strokeOpacity=".4"/>
    </g>}
    {projection.ingress === 'traversed' && <g transform="translate(362 147)" className="d5-packet-glyph">
      <path d="M-15-8 0-15 15-8 15 8 0 15-15 8Z" fill="#085a96" stroke="#8beaff" strokeWidth="1.2"/><path d="m-15-8 15 7 15-7M0-1v16" fill="none" stroke="#9bedff" strokeWidth="1.2"/>
    </g>}
    {blocked && <g transform="translate(713 149)" className="d5-stop">
      <circle r="19" fill="#7f2335" stroke="#ff5c72" strokeWidth="6" opacity=".45"/>
      <circle r="16" fill="#992238" stroke="#fff1f4" strokeWidth="2.8"/>
      <path d="M-8 0H8" stroke="white" strokeWidth="3" strokeLinecap="round"/>
    </g>}
    {projection.upstreamResponse === 'traversed' && projection.decision === 'block' && <g transform="translate(703 217)" className="d5-stop">
      <circle r="14" fill="#992238" stroke="#fff1f4" strokeWidth="2.5"/><path d="M-6 0H6" stroke="white" strokeWidth="2.5"/>
    </g>}
  </svg>
}

type TopologyProps = {
  trace: StudioCase; projection: JourneyProjection; current?: string; locale: Locale;
  selected: Lane | null; onSelect: (lane: Lane) => void; t: Translate
}
export function StudioTopology({ trace, projection, current, locale, selected, onSelect, t }: TopologyProps) {
  const copy = labels[locale]
  const decision = verdict(trace, projection, locale)
  const receipt = receiptText(trace, projection, locale)
  const displayState = projection.decision === null ? 'future' : trace.state
  const httpStatus = projection.responseStatus
  return <section className="d5-topology" data-verdict={displayState} data-receipt={projection.targetReceipt ?? 'unknown'} data-return={projection.returnFrom ?? 'unknown'} aria-label={copy.topology}>
    <TopologyArt projection={projection} current={current} title={t('Schéma logique des échanges HTTP entre Runner, WAF et cible', 'Logical HTTP exchange diagram for Runner, WAF and target')}/>
    <div className="d5-zone runner">{t('Zone cliente', 'Client zone')}</div>
    <div className="d5-zone waf">{t('Périmètre WAF', 'WAF perimeter')}</div>
    <div className="d5-zone target">{t('Zone app', 'App zone')}</div>
    <div className="d5-http-card request"><span className="d5-http-icon"><Braces size={15}/></span><div><strong>{copy.request} HTTP</strong><span><b>{trace.request.method}</b> <code>{safeExcerpt(trace.request.path, 45)}</code></span></div></div>
    {httpStatus != null && <div className={`d5-http-card response ${projection.returnFrom ?? 'unattributed'}`} data-source={projection.returnFrom ?? 'unknown'}>
      <span className="d5-http-icon">{projection.returnFrom ? <ArrowDownLeft size={17}/> : <CircleHelp size={17}/>}</span>
      <div><strong>{copy.response} HTTP</strong><span><b>{httpStatus}</b> <code>{projection.returnFrom ? trace.response.reason : copy.unknownOrigin}</code></span></div>
    </div>}
    <div className="d5-wire-state" data-segment={projection.forward}>
      {projection.forward === 'not-executed' ? <X size={14}/> : projection.forward === 'unknown' ? <CircleHelp size={14}/> : null}
      {copy.segment[projection.forward]}
    </div>
    <button className="d5-equipment runner" onClick={() => onSelect('runner')} aria-pressed={selected === 'runner'}>
      <Monitor className="device-icon"/><span><strong>Runner</strong><small>{trace.runner}</small></span><em>{copy.sent}</em>
    </button>
    <button className="d5-equipment waf" onClick={() => onSelect('waf')} aria-pressed={selected === 'waf'}>
      <span className="d5-waf-version">{trace.waf.engine}{trace.waf.version && ` ${trace.waf.version}`}{trace.waf.ruleset && ` · ${trace.waf.ruleset}`}</span>
      <strong className="d5-waf-decision">{trace.state === 'blocked' && projection.decision === 'block' ? <ShieldAlert size={18}/> : <Shield size={18}/>} {decision}</strong>
      <small>{projection.scoreVisible && trace.score ? `${copy.score} : ${trace.score.total} / ${trace.score.threshold}` : copy.mode[trace.waf.mode]}</small>
    </button>
    <button className="d5-equipment target" onClick={() => onSelect('target')} aria-pressed={selected === 'target'}>
      <Server className="device-icon"/><span><strong>{copy.target}</strong><small>{trace.target.address}</small></span>
      <em>{projection.targetReceipt === 'not-reached' && <X size={14}/>} {receipt}{projection.targetReceipt && projection.targetReceipt !== 'unknown' && trace.target.receipt.evidence.grade !== 'observed' ? ` (${gradeText(trace.target.receipt.evidence.grade, locale)})` : ''}</em>
    </button>
    {projection.rulesVisible && trace.rules.some(rule => rule.role === 'contribution') && <div className="d5-map-rule">
      {trace.rules.filter(rule => rule.role === 'contribution').slice(0, 1).map(rule =>
        <span key={rule.id}><b>{rule.id}</b><span>{rule.label[locale === 'fr' ? 0 : 1]}</span><em>+{rule.points} pts · {rule.severity}</em></span>)}
    </div>}
    {projection.forward === 'not-executed' && <CircleMinus className="d5-stop-mobile" size={16} aria-hidden="true"/>}
    <span className="d5-logical">{copy.logical}</span>
  </section>
}
