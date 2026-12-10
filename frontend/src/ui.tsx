import { useEffect, useId, useRef, type ReactNode } from 'react'
import { ArrowLeftRight, Braces, CircleCheck, CodeXml, Command, Folder, Layers3, Orbit, Sparkles, X } from 'lucide-react'
import type { Actor, Project } from './types'

export const actorNames = { codex: 'Codex', claude: 'Claude', owner: 'You' }
const statusNames: Record<string, string> = {
  active: 'Active', review: 'In review', planned: 'Planned', open: 'Open', complete: 'Completed',
  pending: 'Pending review', approved: 'Approved', rejected: 'Rejected',
}

export function BrandMark() {
  return <span className="brand-mark"><Orbit size={22} strokeWidth={1.8} aria-hidden="true" /></span>
}

export function Avatar({ actor, small = false }: { actor: Actor; small?: boolean }) {
  const Icon = actor === 'codex' ? CodeXml : actor === 'claude' ? Sparkles : CircleCheck
  return <span className={`avatar ${actor} ${small ? 'avatar-small' : ''}`}><Icon size={small ? 13 : 16} aria-hidden="true" /></span>
}

export function ProjectIcon({ category }: { category: Project['category'] }) {
  const Icon = category === 'product' ? Orbit : category === 'engineering' ? Braces : Layers3
  return <span className={`project-icon ${category}`}><Icon size={20} strokeWidth={1.8} aria-hidden="true" /></span>
}

export function Status({ value }: { value: string }) {
  return <span className={`status status-${value}`}><span aria-hidden="true" />{statusNames[value] ?? value}</span>
}

export function AssistantFlow({ from, to }: { from: 'codex' | 'claude'; to: 'codex' | 'claude' }) {
  return <span className="assistant-flow"><Avatar actor={from} small />{actorNames[from]}<ArrowLeftRight size={13} aria-label="to" /><Avatar actor={to} small />{actorNames[to]}</span>
}

export function DateText({ date }: { date: string }) {
  return <time dateTime={date}>{new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(new Date(date))}</time>
}

export function Shortcut() {
  const mac = /Mac|iPhone|iPad/.test(navigator.userAgent)
  return <kbd>{mac ? <Command size={12} aria-label="Command" /> : 'Ctrl'} K</kbd>
}

export function Empty({ title, description }: { title: string; description: string }) {
  return <div className="empty"><Folder size={25} strokeWidth={1.5} /><strong>{title}</strong><span>{description}</span></div>
}

export function Modal({ title, onClose, children, kind = '', busy = false }: {
  title: string; onClose: () => void; children: ReactNode; kind?: string; busy?: boolean
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => {
    const element = dialog.current
    if (!element) return
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    element.showModal()
    return () => {
      if (element.open) element.close()
      if (previousFocus?.isConnected) previousFocus.focus()
    }
  }, [])
  return <dialog ref={dialog} className={`modal ${kind}`} aria-labelledby={titleId}
    onCancel={(event) => { event.preventDefault(); if (!busy) onClose() }}
    onClick={(event) => {
      if (busy || event.target !== event.currentTarget) return
      const box = event.currentTarget.getBoundingClientRect()
      if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) onClose()
    }}>
    <header className="modal-header"><h2 id={titleId}>{title}</h2><button className="icon-button" type="button" onClick={onClose} aria-label="Close dialog" disabled={busy}><X size={21} /></button></header>
    {children}
  </dialog>
}
