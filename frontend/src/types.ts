export type Assistant = 'codex' | 'claude'
export type Actor = Assistant | 'owner'
export type ProjectStatus = 'active' | 'review' | 'planned'
export type HandoffStatus = 'open' | 'complete'
export type ProposalStatus = 'pending' | 'approved' | 'rejected'

export interface Project {
  id: string
  name: string
  description: string
  status: ProjectStatus
  category: 'product' | 'engineering' | 'operations'
  nextAction: string
  updatedAt: string
}

export interface HandoffDraft {
  projectId: string
  title: string
  from: Assistant
  to: Assistant
  summary: string
  nextAction: string
  reference: string
}

export interface Handoff extends HandoffDraft {
  id: string
  status: HandoffStatus
  createdAt: string
}

export interface Proposal {
  id: string
  projectId: string
  title: string
  summary: string
  change: string
  target: string
  author: Assistant
  status: ProposalStatus
  createdAt: string
}

export interface MemoryEntry {
  id: string
  projectId: string | null
  title: string
  category: 'decision' | 'preference' | 'project'
  path: string
  content: string
  updatedAt: string
}

export interface Activity {
  id: string
  actor: Actor
  description: string
  createdAt: string
  target: { kind: 'project' | 'handoff' | 'proposal' | 'memory'; id: string }
}

export interface Workspace {
  revision: string
  projects: Project[]
  handoffs: Handoff[]
  proposals: Proposal[]
  memory: MemoryEntry[]
  activity: Activity[]
}
