import { Activity as ActivityIcon, ArrowDownRight, ArrowLeftRight, ArrowRight, BookOpen, ChevronRight, FileText, FolderKanban, GitPullRequest, Plus } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Activity, Handoff, MemoryEntry, Project, Proposal, Workspace } from './types'
import { actorNames, AssistantFlow, Avatar, DateText, Empty, ProjectIcon, Status } from './ui'

export const routes = ['overview', 'chat', 'projects', 'handoffs', 'proposals', 'memory'] as const
export type Page = typeof routes[number]
export type DetailPage = Exclude<Page, 'overview' | 'chat'>

export const titles: Record<Page, string> = {
  overview: 'Overview', chat: 'Chat', projects: 'Projects', handoffs: 'Handoffs', proposals: 'Proposals', memory: 'Memory',
}
export const targetPages: Record<Activity['target']['kind'], DetailPage> = {
  project: 'projects', handoff: 'handoffs', proposal: 'proposals', memory: 'memory',
}

export const href = (page: Page, id?: string) => `#/${page}${id ? `/${encodeURIComponent(id)}` : ''}`
export const projectName = (workspace: Workspace, projectId: string) => workspace.projects.find((project) => project.id === projectId)?.name ?? 'Project'

export function ProjectList({ projects }: { projects: Project[] }) {
  if (!projects.length) return <Empty title="No projects" description="Projects from the workspace will appear here." />
  return <div className="list">
    {projects.map((project) => <a className="list-row project-row" href={href('projects', project.id)} key={project.id}>
      <ProjectIcon category={project.category} />
      <span className="row-text"><strong>{project.name}</strong><span>{project.description}</span></span>
      <Status value={project.status} /><ChevronRight size={17} className="row-arrow" aria-hidden="true" />
    </a>)}
  </div>
}

export function HandoffList({ handoffs, workspace }: { handoffs: Handoff[]; workspace: Workspace }) {
  if (!handoffs.length) return <Empty title="No handoffs here" description="Create a handoff or try a different filter." />
  return <div className="list">
    {handoffs.map((item) => <a className="list-row record-row" href={href('handoffs', item.id)} key={item.id}>
      <span className="record-icon handoff-icon"><ArrowLeftRight size={18} aria-hidden="true" /></span>
      <span className="row-text"><strong>{item.title}</strong><span>{projectName(workspace, item.projectId)}</span></span>
      <AssistantFlow from={item.from} to={item.to} />
      <Status value={item.status} /><ChevronRight size={17} className="row-arrow" aria-hidden="true" />
    </a>)}
  </div>
}

export function ProposalList({ proposals, workspace }: { proposals: Proposal[]; workspace: Workspace }) {
  if (!proposals.length) return <Empty title="No proposals here" description="Try a different review status." />
  return <div className="list">
    {proposals.map((item) => <a className="list-row record-row" href={href('proposals', item.id)} key={item.id}>
      <span className="record-icon proposal-icon"><GitPullRequest size={18} aria-hidden="true" /></span>
      <span className="row-text"><strong>{item.title}</strong><span>{projectName(workspace, item.projectId)}</span></span>
      <span className="proposal-author"><Avatar actor={item.author} small />{actorNames[item.author]}</span>
      <Status value={item.status} /><ChevronRight size={17} className="row-arrow" aria-hidden="true" />
    </a>)}
  </div>
}

export const memoryLabels = { decision: 'Decision', preference: 'Preference', project: 'Project context' }

export function MemoryList({ entries }: { entries: MemoryEntry[] }) {
  if (!entries.length) return <Empty title="No memory entries here" description="Try a different category." />
  return <div className="list">
    {entries.map((item) => <a className="list-row" href={href('memory', item.id)} key={item.id}>
      <span className="record-icon memory-icon"><BookOpen size={18} aria-hidden="true" /></span>
      <span className="row-text"><strong>{item.title}</strong><span>{item.path}</span></span>
      <span className="memory-label">{memoryLabels[item.category]}</span><ChevronRight size={17} className="row-arrow" aria-hidden="true" />
    </a>)}
  </div>
}

function ActivityList({ activity }: { activity: Activity[] }) {
  if (!activity.length) return <Empty title="No activity yet" description="Workspace updates will appear here." />
  return <div className="activity-list">
    {activity.map((event) => <a className="activity-row" href={href(targetPages[event.target.kind], event.target.id)} key={event.id}>
      <Avatar actor={event.actor} />
      <span className="activity-text"><strong>{event.description}</strong><span>{event.actor === 'owner' ? 'Workspace owner' : actorNames[event.actor]} <span aria-hidden="true">·</span> <DateText date={event.createdAt} /></span></span>
    </a>)}
  </div>
}

export function Overview({ workspace, onNew, usage }: { workspace: Workspace; onNew: () => void; usage: ReactNode }) {
  const open = workspace.handoffs.filter((item) => item.status === 'open')
  const stats = [
    { page: 'projects', label: 'Active projects', count: workspace.projects.filter((item) => item.status === 'active').length, Icon: FolderKanban, className: 'product' },
    { page: 'handoffs', label: 'Open handoffs', count: open.length, Icon: ArrowLeftRight, className: 'engineering' },
    { page: 'proposals', label: 'Pending proposals', count: workspace.proposals.filter((item) => item.status === 'pending').length, Icon: GitPullRequest, className: 'operations' },
  ] as const
  return <>
    <header className="page-heading overview-heading">
      <div><h1>Workspace overview</h1><p>Shared context, assistant usage, and work in motion.</p></div>
      <button className="button button-primary" onClick={onNew} disabled={!workspace.projects.length}><Plus size={18} /> New handoff</button>
    </header>
    {usage}
    <section className="stats" aria-label="Workspace summary">
      {stats.map(({ page, label, count, Icon, className }) => <a className="stat" href={href(page)} key={page}>
        <span className={`stat-icon ${className}`}><Icon size={20} strokeWidth={1.8} aria-hidden="true" /></span>
        <span className="stat-copy"><strong>{count}</strong><span>{label}</span></span>
        <ArrowDownRight size={17} className="stat-arrow" aria-hidden="true" />
      </a>)}
    </section>
  </>
}

export function OverviewRecords({ workspace }: { workspace: Workspace }) {
  const open = workspace.handoffs.filter((item) => item.status === 'open')
  return <>
    <div className="overview-grid">
      <section className="panel" aria-labelledby="projects-title">
        <div className="panel-heading"><h2 id="projects-title">Projects</h2><a href={href('projects')}>View all <ArrowRight size={15} aria-hidden="true" /></a></div>
        <ProjectList projects={workspace.projects.slice(0, 4)} />
      </section>
      <section className="panel activity-panel" aria-labelledby="activity-title">
        <div className="panel-heading"><h2 id="activity-title">Recent activity</h2><ActivityIcon size={18} className="muted" aria-hidden="true" /></div>
        <ActivityList activity={workspace.activity.slice(0, 4)} />
      </section>
    </div>
    <section className="panel overview-handoffs" aria-labelledby="handoffs-title">
      <div className="panel-heading"><h2 id="handoffs-title">Open handoffs</h2><a href={href('handoffs')}>View all <ArrowRight size={15} aria-hidden="true" /></a></div>
      <HandoffList handoffs={open.slice(0, 3)} workspace={workspace} />
    </section>
  </>
}

export const pageDescriptions: Record<DetailPage, string> = {
  projects: 'Find the current goal and next action for each project.',
  handoffs: 'Pass work between Codex and Claude and track what’s still open.',
  proposals: 'Review changes before they enter shared memory.',
  memory: 'Read the project context, decisions, and preferences you’ve approved.',
}

export function SearchResults({ workspace, query, onSelect }: {
  workspace: Workspace; query: string; onSelect: (page: DetailPage, id: string) => void
}) {
  const results = [
    ...workspace.projects.map((item) => ({ page: 'projects' as const, id: item.id, title: item.name, context: item.description })),
    ...workspace.handoffs.map((item) => ({ page: 'handoffs' as const, id: item.id, title: item.title, context: `${item.summary} ${item.nextAction}` })),
    ...workspace.proposals.map((item) => ({ page: 'proposals' as const, id: item.id, title: item.title, context: item.summary })),
    ...workspace.memory.map((item) => ({ page: 'memory' as const, id: item.id, title: item.title, context: `${item.path} ${item.content}` })),
  ]
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  const matches = results.filter((item) => terms.every((term) => `${item.title} ${item.context}`.toLowerCase().includes(term))).slice(0, 12)
  if (!matches.length) return <Empty title="No matches" description="Try a different title or keyword." />
  return <ul className="search-results">
    {matches.map((item) => <li key={`${item.page}-${item.id}`}><button onClick={() => onSelect(item.page, item.id)}><FileText size={17} aria-hidden="true" /><span><strong>{item.title}</strong><small>{titles[item.page]}</small></span><ChevronRight size={16} aria-hidden="true" /></button></li>)}
  </ul>
}
