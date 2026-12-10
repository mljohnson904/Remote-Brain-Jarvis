import { demoWorkspace } from './demo'
import type { Activity, HandoffDraft, HandoffStatus, MemoryEntry, ProposalStatus, Workspace } from './types'

const storageKey = 'remote-brain.workspace.v1'
export const isDemo = import.meta.env.VITE_DATA_MODE !== 'api'

export class WorkspaceApiError extends Error {
  constructor(message: string, readonly status: number) { super(message) }
}

function readDemo(): Workspace {
  const value = localStorage.getItem(storageKey)
  if (!value) return demoWorkspace
  try {
    const stored = JSON.parse(value) as Workspace
    if ([stored.projects, stored.handoffs, stored.proposals, stored.memory, stored.activity].every(Array.isArray)) return stored
  } catch {
    // Restore the initial sample data if a saved copy can no longer be read.
  }
  return demoWorkspace
}

function saveDemo(workspace: Workspace, event: Omit<Activity, 'id' | 'createdAt'>): Workspace {
  const next = {
    ...workspace,
    activity: [{ ...event, id: crypto.randomUUID(), createdAt: new Date().toISOString() }, ...workspace.activity],
  }
  localStorage.setItem(storageKey, JSON.stringify(next))
  return next
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`/api/v1/${path}`, {
    ...init,
    credentials: 'same-origin',
    headers: init?.body ? { Accept: 'application/json', 'Content-Type': 'application/json' } : { Accept: 'application/json' },
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new WorkspaceApiError(error?.error?.message || `Workspace request failed (${response.status}).`, response.status)
  }
  return response
}

async function request(path: string, init?: RequestInit): Promise<Workspace> {
  const response = await send(path, init)
  const workspace = await response.json().catch(() => null) as Workspace | null
  if (!workspace || typeof workspace.revision !== 'string' || ![workspace.projects, workspace.handoffs, workspace.proposals, workspace.memory, workspace.activity].every(Array.isArray)) {
    throw new Error('The server returned an invalid workspace snapshot.')
  }
  return workspace
}

export async function signInWorkspace(token: string) {
  await send('session', { method: 'POST', body: JSON.stringify({ token }) })
  return loadWorkspace()
}

export async function signOutWorkspace() {
  await send('session', { method: 'DELETE' })
}

export async function loadWorkspace(): Promise<Workspace> {
  return isDemo ? readDemo() : request('workspace')
}

export async function createHandoff(draft: HandoffDraft): Promise<Workspace> {
  if (!isDemo) return request('handoffs', { method: 'POST', body: JSON.stringify(draft) })
  const workspace = readDemo()
  const handoff = { ...draft, id: crypto.randomUUID(), createdAt: new Date().toISOString(), status: 'open' as const }
  return saveDemo({ ...workspace, handoffs: [handoff, ...workspace.handoffs] }, {
    actor: 'owner', description: 'Created a handoff', target: { kind: 'handoff', id: handoff.id },
  })
}

export async function setHandoffStatus(id: string, status: HandoffStatus): Promise<Workspace> {
  if (!isDemo) return request(`handoffs/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify({ status }) })
  const workspace = readDemo()
  if (!workspace.handoffs.some((handoff) => handoff.id === id)) throw new Error('This handoff is no longer available.')
  const handoffs = workspace.handoffs.map((handoff) => handoff.id === id ? { ...handoff, status } : handoff)
  return saveDemo({ ...workspace, handoffs }, {
    actor: 'owner', description: status === 'complete' ? 'Completed a handoff' : 'Reopened a handoff',
    target: { kind: 'handoff', id },
  })
}

export async function reviewProposal(id: string, status: Exclude<ProposalStatus, 'pending'>, revision: string): Promise<Workspace> {
  if (!isDemo) return request(`proposals/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify({ status, revision }) })
  const workspace = readDemo()
  const proposal = workspace.proposals.find((item) => item.id === id)
  if (proposal?.status !== 'pending') throw new Error('This proposal has already been reviewed or is unavailable.')
  const proposals = workspace.proposals.map((item) => item.id === id ? { ...item, status } : item)
  let memory = workspace.memory
  if (status === 'approved') {
    const existing = memory.find((entry) => entry.path === proposal.target)
    const updatedAt = new Date().toISOString()
    const entry: MemoryEntry = existing
      ? { ...existing, content: `${existing.content}\n\n${proposal.change}`, updatedAt }
      : { id: crypto.randomUUID(), projectId: proposal.projectId, title: proposal.title, category: 'project', path: proposal.target, content: proposal.change, updatedAt }
    memory = existing ? memory.map((item) => item.id === entry.id ? entry : item) : [entry, ...memory]
  }
  return saveDemo({ ...workspace, proposals, memory }, {
    actor: 'owner', description: status === 'approved' ? 'Approved a demo proposal' : 'Rejected a demo proposal',
    target: { kind: 'proposal', id },
  })
}
