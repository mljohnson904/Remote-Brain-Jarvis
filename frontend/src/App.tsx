import { useEffect, useState, type FormEvent } from 'react'
import {
  ArrowLeftRight, ArrowUpRight, BookOpen, Check, ChevronRight, CircleAlert, CodeXml, Database,
  FolderKanban, GitPullRequest, KeyRound, LayoutGrid, Link2, LogOut, Menu, MessageSquare, Plus, RefreshCw, Search, X,
} from 'lucide-react'
import Chat from './Chat'
import { chatIsDemo } from './chat-api'
import { createHandoff, isDemo, loadWorkspace, reviewProposal, setHandoffStatus, signInWorkspace, signOutWorkspace, WorkspaceApiError } from './workspace'
import { actorNames, AssistantFlow, Avatar, BrandMark, DateText, Empty, Modal, Shortcut, Status } from './ui'
import {
  HandoffList, href, MemoryList, memoryLabels, Overview, OverviewRecords, pageDescriptions, ProjectList, projectName,
  ProposalList, routes, SearchResults, titles, type DetailPage, type Page,
} from './views'
import type { Assistant, HandoffDraft, Workspace } from './types'
import { BudgetDialog, demoTotals, liveProviders, readBudgets, storeBudgets, studioProviders, UsageDeck, UsageInspector, type TokenTotals } from './usage'

const nav = [
  { page: 'overview', Icon: LayoutGrid }, { page: 'chat', Icon: MessageSquare }, { page: 'projects', Icon: FolderKanban },
  { page: 'handoffs', Icon: ArrowLeftRight }, { page: 'proposals', Icon: GitPullRequest },
  { page: 'memory', Icon: BookOpen },
] as const

function currentRoute(): { page: Page; id?: string } {
  const [, rawPage, rawId] = window.location.hash.slice(1).split('/')
  const page = routes.find((route) => route === rawPage) ?? 'overview'
  try {
    return { page, id: rawId && page !== 'overview' && page !== 'chat' ? decodeURIComponent(rawId) : undefined }
  } catch {
    return { page }
  }
}

const filters = {
  handoffs: [['all', 'All handoffs'], ['open', 'Open'], ['complete', 'Completed']],
  proposals: [['all', 'All proposals'], ['pending', 'Pending'], ['approved', 'Approved'], ['rejected', 'Rejected']],
  memory: [['all', 'All memory'], ['decision', 'Decisions'], ['preference', 'Preferences'], ['project', 'Projects']],
} as const

function WorkspaceSignIn({ error, onSignedIn }: { error: string; onSignedIn: (workspace: Workspace) => void }) {
  const [token, setToken] = useState('')
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState(error)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token.trim() || pending) return
    setPending(true)
    setFailure('')
    try {
      onSignedIn(await signInWorkspace(token.trim()))
    } catch (problem) {
      setFailure(problem instanceof Error ? problem.message : 'Sign-in failed.')
    } finally {
      setPending(false)
    }
  }

  return <section className="panel load-state workspace-signin">
    <KeyRound size={25} aria-hidden="true" /><h1>Sign in to your workspace</h1>
    <form className="handoff-form" onSubmit={(event) => void submit(event)}>
      <label>Jarvis access token<input type="password" autoComplete="off" required value={token} onChange={(event) => setToken(event.target.value)} /></label>
      {failure && <p role="alert" className="form-error">{failure}</p>}
      <button className="button button-primary" disabled={!token.trim() || pending}>{pending ? 'Signing in…' : 'Sign in'}</button>
    </form>
  </section>
}

function WorkspacePage({ workspace, page, onNew }: { workspace: Workspace; page: DetailPage; onNew: () => void }) {
  const [filter, setFilter] = useState('all')
  const visible = (value: string) => filter === 'all' || filter === value
  return <div className="workspace-page">
    <header className="page-heading">
      <div><h1>{titles[page]}</h1><p>{pageDescriptions[page]}</p></div>
      {page === 'handoffs' && <button className="button button-primary" onClick={onNew} disabled={!workspace.projects.length}><Plus size={18} /> New handoff</button>}
    </header>
    {page !== 'projects' && <div className="filter-group" role="group" aria-label={`Filter ${titles[page].toLowerCase()}`}>
      {filters[page].map(([value, label]) => <button key={value} aria-pressed={filter === value} onClick={() => setFilter(value)}>{label}</button>)}
    </div>}
    <section className="panel" aria-label={titles[page]}>
      {page === 'projects' && <ProjectList projects={workspace.projects} />}
      {page === 'handoffs' && <HandoffList handoffs={workspace.handoffs.filter((item) => visible(item.status))} workspace={workspace} />}
      {page === 'proposals' && <ProposalList proposals={workspace.proposals.filter((item) => visible(item.status))} workspace={workspace} />}
      {page === 'memory' && <MemoryList entries={workspace.memory.filter((item) => visible(item.category))} />}
    </section>
  </div>
}

function HandoffForm({ workspace, projectId, onClose, onSave, busy, error }: {
  workspace: Workspace; projectId: string; onClose: () => void; onSave: (draft: HandoffDraft) => void; busy: boolean; error: string
}) {
  const [from, setFrom] = useState<Assistant>('codex')
  const to = from === 'codex' ? 'claude' : 'codex'
  const [formError, setFormError] = useState('')
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const data = new FormData(event.currentTarget)
    const value = (name: string) => String(data.get(name) ?? '').trim()
    const draft: HandoffDraft = { projectId: value('projectId'), title: value('title'), from, to, summary: value('summary'), nextAction: value('nextAction'), reference: value('reference') }
    if (!draft.title || !draft.summary || !draft.nextAction || !draft.projectId) {
      setFormError('Enter a project, title, summary, and next action.')
      return
    }
    setFormError('')
    onSave(draft)
  }
  return <Modal title="New handoff" onClose={onClose} busy={busy}>
    <form onSubmit={submit} className="handoff-form">
      <label>Title<input autoFocus name="title" required maxLength={120} placeholder="What should the next assistant pick up?" /></label>
      <label>Project<select name="projectId" required defaultValue={projectId}><option value="" disabled>Select a project</option>{workspace.projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
      <label>Direction<select value={from} onChange={(event) => setFrom(event.target.value as Assistant)}><option value="codex">Codex to Claude</option><option value="claude">Claude to Codex</option></select></label>
      <label>Summary<textarea name="summary" rows={3} required maxLength={4000} placeholder="What changed and what did you check?" /></label>
      <label>Next action<textarea name="nextAction" rows={2} required maxLength={2000} placeholder="What should happen next?" /></label>
      <label>Reference <span className="optional">Optional</span><input name="reference" maxLength={500} placeholder="File path, PR link, or commit" /></label>
      {(formError || error) && <p className="form-error" role="alert">{formError || error}</p>}
      <div className="modal-actions"><button type="button" className="button button-secondary" onClick={onClose} disabled={busy}>Cancel</button><button type="submit" className="button button-primary" disabled={busy}>{busy ? 'Creating…' : 'Create handoff'}</button></div>
    </form>
  </Modal>
}

function Detail({ workspace, page, id, onClose, onMutation, busy, error, notice, onNew }: {
  workspace: Workspace; page: Page; id: string; onClose: () => void; busy: boolean; error: string; notice: string;
  onMutation: (operation: () => Promise<Workspace>, message: string) => void; onNew: () => void
}) {
  const project = page === 'projects' ? workspace.projects.find((item) => item.id === id) : undefined
  const handoff = page === 'handoffs' ? workspace.handoffs.find((item) => item.id === id) : undefined
  const proposal = page === 'proposals' ? workspace.proposals.find((item) => item.id === id) : undefined
  const entry = page === 'memory' ? workspace.memory.find((item) => item.id === id) : undefined
  const [linkMessage, setLinkMessage] = useState('')
  const actionsError = error && <p className="form-error" role="alert">{error}</p>
  const actionNotice = notice && <p className="link-message" role="status">{notice}</p>

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setLinkMessage('Link copied')
    } catch {
      setLinkMessage('Copy the link from your address bar.')
    }
  }

  if (project) return <Modal title={project.name} onClose={onClose}>
    <div className="detail-content">
      <div className="detail-meta"><Status value={project.status} /><span>Updated <DateText date={project.updatedAt} /></span></div>
      <p>{project.description}</p><div className="detail-block"><h3>Next action</h3><p>{project.nextAction}</p></div>
      <div className="detail-block"><h3>Project handoffs</h3><HandoffList handoffs={workspace.handoffs.filter((item) => item.projectId === project.id)} workspace={workspace} /></div>
      <div className="modal-actions"><button className="button button-primary" onClick={onNew}><Plus size={17} /> New handoff</button></div>
    </div>
  </Modal>
  if (handoff) return <Modal title={handoff.title} onClose={onClose} busy={busy}>
    <div className="detail-content">
      <div className="detail-meta"><Status value={handoff.status} /><a href={href('projects', handoff.projectId)}>{projectName(workspace, handoff.projectId)}</a><DateText date={handoff.createdAt} /></div>
      <AssistantFlow from={handoff.from} to={handoff.to} />
      <div className="detail-block"><h3>Summary</h3><p>{handoff.summary}</p></div>
      <div className="detail-block"><h3>Next action</h3><p>{handoff.nextAction}</p></div>
      {handoff.reference && <div className="detail-block"><h3>Reference</h3><code>{handoff.reference}</code></div>}
      {actionsError}
      {actionNotice}
      {linkMessage && <p className="link-message" role="status">{linkMessage}</p>}
      <div className="modal-actions">
        {!isDemo && <button className="button button-secondary" onClick={copyLink} disabled={busy}><Link2 size={17} /> Copy link</button>}
        <button className="button button-primary" disabled={busy} onClick={() => {
          const status = handoff.status === 'open' ? 'complete' : 'open'
          onMutation(() => setHandoffStatus(handoff.id, status), status === 'complete' ? 'Handoff completed' : 'Handoff reopened')
        }}>{busy ? 'Saving…' : handoff.status === 'open' ? 'Mark complete' : 'Reopen handoff'}</button>
      </div>
    </div>
  </Modal>
  if (proposal) return <Modal title={proposal.title} onClose={onClose} busy={busy}>
    <div className="detail-content">
      <div className="detail-meta"><Status value={proposal.status} /><span><Avatar actor={proposal.author} small /> {actorNames[proposal.author]}</span><DateText date={proposal.createdAt} /></div>
      <p>{proposal.summary}</p><div className="detail-block"><h3>Proposed change</h3><p>{proposal.change}</p></div>
      <div className="detail-block"><h3>Target file</h3><code>{proposal.target}</code></div>
      {actionsError}
      {actionNotice}
      {proposal.status === 'pending' && <div className="modal-actions">
        <button className="button button-secondary" disabled={busy} onClick={() => onMutation(() => reviewProposal(proposal.id, 'rejected', workspace.revision), 'Proposal rejected')}>Reject proposal</button>
        <button className="button button-primary" disabled={busy} onClick={() => onMutation(() => reviewProposal(proposal.id, 'approved', workspace.revision), 'Proposal approved')}>{busy ? 'Saving…' : 'Approve proposal'}</button>
      </div>}
    </div>
  </Modal>
  if (entry) return <Modal title={entry.title} onClose={onClose}>
    <div className="detail-content">
      <div className="detail-meta"><span className="memory-label">{memoryLabels[entry.category]}</span><span>Updated <DateText date={entry.updatedAt} /></span></div>
      <div className="detail-block"><h3>Approved context</h3><p>{entry.content}</p></div>
      <div className="detail-block"><h3>Source file</h3><code>{entry.path}</code></div>
    </div>
  </Modal>
  return <Modal title="Record unavailable" onClose={onClose}><Empty title="This record could not be found" description="Check the link or return to the workspace." /></Modal>
}

export default function App() {
  const [route, setRoute] = useState(currentRoute)
  const [providers, setProviders] = useState(chatIsDemo ? studioProviders : liveProviders)
  const [totals, setTotals] = useState<TokenTotals>(chatIsDemo ? demoTotals : {})
  const [budgets, setBudgets] = useState(() => readBudgets(chatIsDemo))
  const [editBudgets, setEditBudgets] = useState(false)
  const [workspace, setWorkspace] = useState<Workspace>()
  const [loadError, setLoadError] = useState('')
  const [needsSignIn, setNeedsSignIn] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [create, setCreate] = useState(false)
  const [search, setSearch] = useState(false)
  const [query, setQuery] = useState('')
  const [menu, setMenu] = useState(false)
  const [notice, setNotice] = useState('')

  function refresh() {
    setLoadError('')
    void loadWorkspace().then((result) => { setWorkspace(result); setNeedsSignIn(false) }).catch((failure: unknown) => {
      if (failure instanceof WorkspaceApiError && failure.status === 401) {
        setWorkspace(undefined)
        setNeedsSignIn(true)
        return
      }
      setLoadError(failure instanceof Error ? failure.message : 'Unable to reach the workspace.')
    })
  }

  useEffect(refresh, [])
  useEffect(() => {
    function update() {
      const next = currentRoute()
      setRoute(next)
      setMenu(false)
      setError('')
    }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])

  useEffect(() => {
    function shortcuts(event: KeyboardEvent) {
      if (event.key === 'Escape') setMenu(false)
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k' && workspace && !create && !busy) {
        event.preventDefault()
        setSearch((previous) => !previous)
        setQuery('')
      }
    }
    window.addEventListener('keydown', shortcuts)
    return () => window.removeEventListener('keydown', shortcuts)
  }, [workspace, create, busy])

  useEffect(() => {
    if (!notice) return
    const timeout = window.setTimeout(() => setNotice(''), 5200)
    return () => window.clearTimeout(timeout)
  }, [notice])

  async function mutate(operation: () => Promise<Workspace>, message: string, after?: (result: Workspace) => void) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const result = await operation()
      setWorkspace(result)
      setNotice(message)
      after?.(result)
    } catch (failure) {
      if (failure instanceof WorkspaceApiError && failure.status === 401) {
        setWorkspace(undefined)
        setNeedsSignIn(true)
        setCreate(false)
      } else setError(failure instanceof Error ? failure.message : 'Unable to save the change.')
    } finally {
      setBusy(false)
    }
  }

  function openCreate() { setError(''); setNotice(''); setCreate(true) }
  async function signOut() {
    try {
      await signOutWorkspace()
      setWorkspace(undefined)
      refresh()
    } catch (failure) {
      setLoadError(failure instanceof Error ? failure.message : 'Unable to sign out.')
    }
  }
  const meterProps = { providers, totals, budgets, demo: chatIsDemo, onBudget: () => setEditBudgets(true) }
  const quickChat = route.page === 'overview' && !!workspace && !loadError
  const showChat = quickChat || route.page === 'chat'

  const pending = workspace?.proposals.filter((item) => item.status === 'pending').length ?? 0
  const handoffs = workspace?.handoffs.filter((item) => item.status === 'open').length ?? 0

  return <div className="app-shell">
    <a href="#main-content" className="skip" onClick={(event) => { event.preventDefault(); document.getElementById('main-content')?.focus() }}>Skip to content</a>
    {menu && <button className="mobile-overlay" aria-label="Close navigation" onClick={() => setMenu(false)} />}
    <aside id="navigation" className={`sidebar ${menu ? 'menu-open' : ''}`}>
      <a className="brand" href={href('overview')} onClick={() => setMenu(false)}>
        <BrandMark /><span><strong>Remote Brain</strong><small>Jarvis Workspace</small></span>
      </a>
      <button className="icon-button menu-close" onClick={() => setMenu(false)} aria-label="Close navigation"><X size={21} /></button>
      <div className="sidebar-body">
        <p className="nav-label">Workspace</p>
        <nav aria-label="Workspace navigation">
          {nav.map(({ page, Icon }) => <a href={href(page)} className={route.page === page ? 'nav-active' : ''} aria-current={route.page === page ? 'page' : undefined} onClick={() => setMenu(false)} key={page}>
            <Icon size={19} strokeWidth={1.8} aria-hidden="true" /><span>{titles[page]}</span>
            {page === 'handoffs' && handoffs > 0 && <small>{handoffs}</small>}
            {page === 'proposals' && pending > 0 && <small>{pending}</small>}
          </a>)}
        </nav>
        <div className="assistants">
          <p className="nav-label">Assistants</p>
          {providers.map((provider) => <div key={provider.id}><Avatar actor={provider.id.includes('claude') ? 'claude' : 'codex'} small /><span>{provider.label}</span></div>)}
        </div>
      </div>
      <a className="repo-link" href="https://github.com/mljohnson904/Remote-Brain-Jarvis" target="_blank" rel="noreferrer">
        <span className="repo-icon"><CodeXml size={17} aria-hidden="true" /></span><span><strong>Jarvis repository</strong><small>GitHub</small></span><ArrowUpRight size={15} aria-hidden="true" />
      </a>
    </aside>
    <div className="main-shell">
      <header className="topbar">
        <div className="breadcrumbs"><button className="icon-button menu-toggle" aria-label="Open navigation" aria-controls="navigation" aria-expanded={menu} onClick={() => setMenu(!menu)}><Menu size={22} /></button><span>Workspace</span><ChevronRight size={14} aria-hidden="true" /><strong>{titles[route.page]}</strong></div>
        <div className="top-actions">
          <button className="search-trigger" onClick={() => { setQuery(''); setSearch(true) }} disabled={!workspace} aria-label="Search workspace"><Search size={17} aria-hidden="true" /><span>Search workspace</span><Shortcut /></button>
          {(route.page === 'chat' ? chatIsDemo : isDemo) && <span className="mode"><span /> Demo mode</span>}
          {route.page !== 'chat' && !isDemo && <button className="icon-button" aria-label="Refresh workspace" title="Refresh workspace" onClick={refresh}><RefreshCw size={17} /></button>}
          {route.page !== 'chat' && !isDemo && workspace && <button className="icon-button" aria-label="Sign out of workspace" title="Sign out of workspace" onClick={() => void signOut()}><LogOut size={17} /></button>}
        </div>
      </header>
      <main className="main-content" id="main-content" tabIndex={-1}>
        {route.page === 'chat' ? null : needsSignIn ? <WorkspaceSignIn error={loadError} onSignedIn={(result) => { setWorkspace(result); setNeedsSignIn(false); setLoadError('') }} />
          : loadError ? <section className="panel load-state" role="alert"><CircleAlert size={28} /><h1>Workspace unavailable</h1><p>{loadError}</p><button className="button button-primary" onClick={refresh}>Try again</button></section>
          : !workspace ? <section className="panel load-state" role="status"><Database size={27} /><p>Loading workspace…</p></section>
            : route.page === 'overview' ? <Overview workspace={workspace} onNew={openCreate} usage={<UsageDeck {...meterProps} />} />
              : <WorkspacePage key={route.page} workspace={workspace} page={route.page} onNew={openCreate} />}
        <div hidden={!showChat}>
          <Chat active={showChat} quick={quickChat} inspector={<UsageInspector {...meterProps} />}
            onProviders={setProviders} onUsage={(provider, tokens) => setTotals((current) => ({ ...current, [provider]: (current[provider] ?? 0) + tokens }))} />
        </div>
        {quickChat && workspace && <OverviewRecords workspace={workspace} />}
      </main>
    </div>
    {editBudgets && <BudgetDialog providers={providers} budgets={budgets} onClose={() => setEditBudgets(false)}
      onSave={(value) => { setBudgets(value); storeBudgets(value); setEditBudgets(false) }} />}
    {workspace && search && <Modal title="Search workspace" kind="search-modal" onClose={() => setSearch(false)}>
      <div className="search-input"><Search size={19} aria-hidden="true" /><input autoFocus value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search projects, handoffs, or memory…" aria-label="Search projects, handoffs, proposals, and memory" /></div>
      <SearchResults workspace={workspace} query={query} onSelect={(page, id) => { setSearch(false); window.location.hash = href(page, id) }} />
    </Modal>}
    {workspace && create && <HandoffForm workspace={workspace} projectId={route.page === 'projects' && route.id && workspace.projects.some((project) => project.id === route.id) ? route.id : ''} busy={busy} error={error} onClose={() => setCreate(false)}
      onSave={(draft) => void mutate(() => createHandoff(draft), 'Handoff created', () => { setCreate(false); window.location.hash = href('handoffs') })} />}
    {workspace && !create && !search && route.id && <Detail key={`${route.page}:${route.id}`} workspace={workspace} page={route.page} id={route.id} busy={busy} error={error} notice={notice}
      onClose={() => { setNotice(''); window.location.hash = href(route.page) }} onMutation={(operation, message) => void mutate(operation, message)} onNew={openCreate} />}
    {notice && !route.id && <div className="toast" role="status"><Check size={17} />{notice}<button className="icon-button" onClick={() => setNotice('')} aria-label="Dismiss notification"><X size={17} /></button></div>}
  </div>
}
