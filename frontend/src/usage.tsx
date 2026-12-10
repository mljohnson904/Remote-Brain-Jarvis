import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react'
import { ArrowUpRight, CodeXml, SlidersHorizontal, Sparkles } from 'lucide-react'
import { Modal } from './ui'

export type UsageProvider = { id: string; label: string }
export type TokenTotals = Record<string, number>

export const studioProviders: UsageProvider[] = [
  { id: 'codex', label: 'Codex' }, { id: 'claude-code', label: 'Claude Code' },
]
export const liveProviders: UsageProvider[] = [
  { id: 'chatgpt', label: 'ChatGPT' }, { id: 'claude', label: 'Claude' },
]
export const demoTotals: TokenTotals = { codex: 28_000, 'claude-code': 64_000 }

const budgetKey = 'remote-brain.usage-budgets.v1'
const maxBudget = 1_000_000_000
const numbers = new Intl.NumberFormat()
const compact = new Intl.NumberFormat(undefined, { notation: 'compact', maximumFractionDigits: 1 })

export function readBudgets(demo: boolean): TokenTotals {
  const defaults: TokenTotals = demo ? { codex: 100_000, 'claude-code': 100_000 } : {}
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(budgetKey) ?? 'null')
    if (!saved || typeof saved !== 'object' || Array.isArray(saved)) return defaults
    const valid = Object.entries(saved).filter(([, val]) => Number.isSafeInteger(val) && val >= 0 && val <= maxBudget)
    return { ...defaults, ...Object.fromEntries(valid) }
  } catch {
    return defaults
  }
}

export function storeBudgets(budgets: TokenTotals) {
  try {
    localStorage.setItem(budgetKey, JSON.stringify(budgets))
  } catch {
    // The current tab can still use its in-memory budget.
  }
}

export function LiquidMeter({ provider, used, budget, compactMode = false }: {
  provider: UsageProvider; used?: number; budget?: number; compactMode?: boolean
}) {
  const configured = !!budget
  const consumed = used ?? 0
  const percent = budget ? Math.max(0, budget - consumed) / budget * 100 : 0
  const remaining = Math.ceil(percent)
  const low = configured && remaining <= 20
  const surface = useRef<HTMLDivElement>(null)
  const previousLevel = useRef(percent)
  const Icon = provider.id.includes('claude') ? Sparkles : CodeXml
  const style = { '--fill': `${percent}%` } as CSSProperties

  useEffect(() => {
    const change = percent - previousLevel.current
    previousLevel.current = percent
    if (!change || !surface.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    const tilt = Math.sign(change) * Math.min(11, 3.5 + Math.abs(change) * .32)
    const animation = surface.current.animate([
      { rotate: '0deg' },
      { rotate: `${tilt}deg`, offset: .23 },
      { rotate: `${tilt * -.4}deg`, offset: .52 },
      { rotate: `${tilt * .16}deg`, offset: .76 },
      { rotate: '0deg' },
    ], { duration: 1350, easing: 'ease-in-out' })
    return () => animation.cancel()
  }, [percent])

  return <div className={`usage-meter ${provider.id.includes('claude') ? 'usage-warm' : 'usage-cool'} ${compactMode ? 'usage-meter-compact' : ''}`}>
    <div className="orb-frame">
      <div className={`liquid-orb ${!remaining ? 'orb-empty' : ''}`} style={style}
        role={configured ? 'meter' : undefined} aria-hidden={!configured || undefined} aria-label={`${provider.label} token budget remaining`}
        aria-valuemin={configured ? 0 : undefined} aria-valuemax={configured ? 100 : undefined} aria-valuenow={configured ? remaining : undefined}
        aria-valuetext={configured ? `${remaining}% remaining, ${numbers.format(consumed)} of ${numbers.format(budget)} tokens used` : undefined}>
        <div className="orb-liquid" aria-hidden="true">
          <div className="orb-surface" ref={surface}>
            <div className="orb-wave orb-wave-back" />
            <div className="orb-wave orb-wave-front">
              <div className="orb-current" />
              <div className="orb-bubbles"><i /><i /><i /><i /><i /></div>
            </div>
          </div>
        </div>
        <div className="orb-reflection" aria-hidden="true" />
      </div>
    </div>
    <div className="usage-meter-details">
      <span className="usage-provider"><Icon size={15} aria-hidden="true" />{provider.label}</span>
      <strong className={low ? 'usage-low' : ''}>{configured ? `${remaining}%` : used === undefined ? '—' : compact.format(consumed)}{configured && <small> remaining</small>}</strong>
      <span className="usage-amount">{configured ? `${compact.format(consumed)} / ${compact.format(budget)} tokens used` : used === undefined ? 'No usage reported' : 'tokens reported'}</span>
    </div>
  </div>
}

interface MeterProps {
  providers: UsageProvider[]
  totals: TokenTotals
  budgets: TokenTotals
  demo: boolean
  onBudget: () => void
}

export function UsageDeck({ providers, totals, budgets, demo, onBudget }: MeterProps) {
  return <section className="usage-deck" aria-labelledby="usage-title">
    <div className="usage-intro">
      <div className="usage-kicker"><span /> {demo ? 'Simulated usage' : 'Tab session'}</div>
      <h2 id="usage-title">Assistant usage</h2>
      <p>Track the token budget for each assistant while you work.</p>
      <div className="usage-actions">
        <button type="button" className="button button-secondary" onClick={onBudget}><SlidersHorizontal size={15} aria-hidden="true" /> Edit budgets</button>
        <a href="#/chat" className="usage-chat-link">Open chat <ArrowUpRight size={14} aria-hidden="true" /></a>
      </div>
    </div>
    <div className="usage-orbs">{providers.map((provider) => <LiquidMeter key={provider.id} provider={provider} used={totals[provider.id]} budget={budgets[provider.id]} />)}</div>
  </section>
}

export function UsageInspector({ providers, totals, budgets, demo, onBudget }: MeterProps) {
  return <aside className="panel usage-inspector" aria-labelledby="chat-usage-title">
    <header><h2 id="chat-usage-title">Usage</h2><button type="button" className="icon-button" onClick={onBudget} aria-label="Edit token budgets" title="Edit token budgets"><SlidersHorizontal size={16} /></button></header>
    <p>{demo ? 'Simulated usage' : 'Reported this tab session'}</p>
    <div className="inspector-meters">{providers.map((provider) => <LiquidMeter key={provider.id} provider={provider} used={totals[provider.id]} budget={budgets[provider.id]} compactMode />)}</div>
  </aside>
}

export function BudgetDialog({ providers, budgets, onSave, onClose }: {
  providers: UsageProvider[]; budgets: TokenTotals; onSave: (budgets: TokenTotals) => void; onClose: () => void
}) {
  const [error, setError] = useState('')
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const next = { ...budgets }
    for (const provider of providers) {
      const raw = String(data.get(provider.id) ?? '').trim()
      const value = Number(raw)
      if (!Number.isSafeInteger(value) || (raw && (value < 1 || value > maxBudget))) {
        setError('Enter a whole number from 1 to 1,000,000,000 or leave the budget blank.')
        return
      }
      next[provider.id] = value
    }
    onSave(next)
  }

  return <Modal title="Token budgets" onClose={onClose}>
    <form onSubmit={submit} className="handoff-form">
      <p className="budget-help">Budgets are local targets for this app. The meters use tokens reported by completed replies. Leave a budget blank to show usage without a percentage.</p>
      {providers.map((provider, index) => <label key={provider.id}>{provider.label}<input name={provider.id} inputMode="numeric" min={1} max={maxBudget} step={1} type="number" autoFocus={index === 0} defaultValue={budgets[provider.id] || ''} placeholder="No budget" /></label>)}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="modal-actions"><button type="button" className="button button-secondary" onClick={onClose}>Cancel</button><button className="button button-primary" type="submit">Save budgets</button></div>
    </form>
  </Modal>
}
