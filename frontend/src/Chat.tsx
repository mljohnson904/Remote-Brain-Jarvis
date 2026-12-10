import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ArrowUp, ArrowUpRight, BookOpen, CodeXml, KeyRound, MessageSquare, Plus, Sparkles, Square } from 'lucide-react'
import { ChatApiError, chatIsDemo, readHealth, readProviders, streamChat, type ChatMessage, type ProviderList } from './chat-api'
import { studioProviders, type UsageProvider } from './usage'

type Turn = ChatMessage & {
  label: string
  provider: string
  model?: string
  files?: string[]
}

const sampleProviders: ProviderList = {
  default: 'claude-code',
  providers: studioProviders.map((item) => ({ ...item, model: '', configured: true })),
}
const providerKey = 'remote-brain.chat-provider.v1'
const demoTurns: Turn[] = [
  { role: 'user', provider: 'claude-code', label: 'Claude Code', content: 'What’s next for Remote Brain Jarvis?' },
  { role: 'assistant', provider: 'claude-code', label: 'Claude Code', content: 'Connect the dashboard to the backend, then verify a handoff from a fresh session.' },
  { role: 'user', provider: 'codex', label: 'Codex', content: 'What should I check in that first handoff?' },
  { role: 'assistant', provider: 'codex', label: 'Codex', content: 'Check that the receiving assistant can find the source, understand where the work stopped, and identify the next action.' },
]

function providerIcon(id: string) { return id.includes('claude') ? Sparkles : CodeXml }

function preferredProvider(list: ProviderList) {
  const remembered = localStorage.getItem(providerKey)
  if (list.providers.some((provider) => provider.id === remembered && provider.configured)) return remembered ?? list.default
  if (list.providers.some((provider) => provider.id === list.default && provider.configured)) return list.default
  return list.providers.find((provider) => provider.configured)?.id ?? ''
}

function Message({ turn, streaming = false }: { turn: Turn; streaming?: boolean }) {
  const assistant = turn.role === 'assistant'
  const Icon = assistant ? providerIcon(turn.provider) : MessageSquare
  return <article className={`chat-message ${assistant ? '' : 'chat-user'}`}>
    <span className={`chat-avatar ${assistant && turn.provider.includes('claude') ? 'chat-avatar-claude' : ''}`}><Icon size={17} aria-hidden="true" /></span>
    <div className="chat-message-body">
      <div className="chat-byline"><strong>{assistant ? turn.label : 'You'}</strong>{assistant ? (turn.model && <span>{turn.model}</span>) : <span>to {turn.label}</span>}</div>
      <p>{turn.content || (streaming ? 'Waiting for a reply…' : 'No text returned.')}</p>
      {!!turn.files?.length && <details className="chat-sources"><summary><BookOpen size={13} aria-hidden="true" /> Context files ({turn.files.length})</summary><ul>{turn.files.map((file) => <li key={file}><code>{file}</code></li>)}</ul></details>}
    </div>
  </article>
}

export default function Chat({ active, quick, inspector, onProviders, onUsage }: {
  active: boolean; quick: boolean; inspector: ReactNode; onProviders: (providers: UsageProvider[]) => void; onUsage: (provider: string, tokens: number) => void
}) {
  const [list, setList] = useState<ProviderList | null>(chatIsDemo ? sampleProviders : null)
  const [providerId, setProviderId] = useState(() => chatIsDemo ? preferredProvider(sampleProviders) : '')
  const [turns, setTurns] = useState<Turn[]>(chatIsDemo ? demoTurns : [])
  const [pending, setPending] = useState<Turn | null>(null)
  const [partial, setPartial] = useState('')
  const [prompt, setPrompt] = useState('')
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [authRequired, setAuthRequired] = useState(false)
  const [wantToken, setWantToken] = useState(false)
  const [token, setToken] = useState('')
  const [enteredToken, setEnteredToken] = useState('')
  const [connecting, setConnecting] = useState(!chatIsDemo)
  const activeRequest = useRef<AbortController | null>(null)
  const hasStarted = useRef(false)
  const thread = useRef<HTMLDivElement>(null)

  async function connect(accessToken: string) {
    setConnecting(true)
    setError('')
    setList(null)
    try {
      const health = await readHealth()
      setAuthRequired(health.auth_required)
      if (health.auth_required && !accessToken) {
        setWantToken(true)
        return
      }
      const providers = await readProviders(accessToken)
      setToken(accessToken)
      setEnteredToken('')
      setWantToken(false)
      setList(providers)
      setProviderId(preferredProvider(providers))
    } catch (failure) {
      if (failure instanceof ChatApiError && failure.status === 401) setWantToken(true)
      setError(failure instanceof Error ? failure.message : 'Could not connect to Jarvis.')
    } finally {
      setConnecting(false)
    }
  }

  useEffect(() => {
    if (!chatIsDemo && active && !hasStarted.current) {
      hasStarted.current = true
      void connect('')
    }
  }, [active])

  useEffect(() => {
    if (list) onProviders(list.providers)
  }, [list, onProviders])

  useEffect(() => {
    if (active && thread.current) thread.current.scrollTop = thread.current.scrollHeight
  }, [active, quick, pending, turns])

  const provider = list?.providers.find((item) => item.id === providerId)
  const canSend = !!provider?.configured && !!prompt.trim() && !pending

  function pick(id: string) {
    setProviderId(id)
    localStorage.setItem(providerKey, id)
  }

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSend || !provider || activeRequest.current) return
    setError('')
    setFeedback('')
    const userTurn: Turn = { role: 'user', content: prompt.trim(), provider: provider.id, label: provider.label }
    if (chatIsDemo) {
      setTurns([...turns, userTurn])
      setPrompt('')
      onUsage(provider.id, 4000)
      setFeedback('Added 4,000 simulated tokens. Live replies require the Jarvis backend.')
      return
    }

    const controller = new AbortController()
    activeRequest.current = controller
    setPending(userTurn)
    setPartial('')
    let text = ''
    let files: string[] = []
    try {
      const result = await streamChat({
        provider: provider.id, token, signal: controller.signal,
        messages: [...turns, userTurn].map(({ role, content }) => ({ role, content })),
        onText: (chunk) => {
          text += chunk
          const element = thread.current
          const atEnd = element && element.scrollHeight - element.scrollTop - element.clientHeight < 64
          setPartial(text)
          if (atEnd) requestAnimationFrame(() => { if (element) element.scrollTop = element.scrollHeight })
        },
        onContext: (context) => { files = context },
      })
      if (result.tokens !== undefined) onUsage(result.provider, result.tokens)
      if (!text.trim()) throw new Error('The assistant returned an empty reply. Your message is ready to retry.')
      const label = list?.providers.find((item) => item.id === result.provider)?.label ?? result.provider
      setTurns([...turns, userTurn, { role: 'assistant', content: text, provider: result.provider, label, model: result.model, files }])
      setPrompt('')
      setFeedback(`${label} replied.`)
    } catch (failure) {
      if (controller.signal.aborted) setFeedback('Reply stopped. Your message is ready to resend.')
      else {
        setError(failure instanceof Error ? failure.message : 'The assistant could not reply.')
        if (failure instanceof ChatApiError && failure.status === 401) {
          setToken('')
          setWantToken(true)
          setList(null)
        }
      }
    } finally {
      activeRequest.current = null
      setPending(null)
      setPartial('')
    }
  }

  function newChat() {
    setTurns([])
    setPartial('')
    setPrompt('')
    setError('')
    setFeedback('')
  }

  return <section className={`workspace-page chat-page ${quick ? 'chat-quick' : ''}`} aria-labelledby="chat-title">
    {!quick && <header className="page-heading">
      <div><h1 id="chat-title">Assistant chat</h1><p>Switch assistants and keep the conversation in one place.</p></div>
      <button className="button button-secondary" onClick={newChat} disabled={!!pending || (!turns.length && !prompt)}><Plus size={17} /> New chat</button>
    </header>}
    <div className="chat-split"><div className="panel chat-panel">
      <div className="chat-header">
        <div><MessageSquare size={18} aria-hidden="true" />{quick ? <h2 id="chat-title">Quick chat</h2> : <strong>Conversation</strong>}</div>
        {quick ? <a className="usage-chat-link" href="#/chat">Full chat <ArrowUpRight size={14} aria-hidden="true" /></a> : chatIsDemo ? <span className="chat-demo-label">Sample conversation</span> : authRequired && token && !wantToken &&
          <button className="button button-secondary" disabled={!!pending} onClick={() => { setWantToken(true); setToken(''); setList(null) }}><KeyRound size={15} /> Change access token</button>}
      </div>
      <div className="chat-thread" ref={thread} aria-label="Conversation messages" tabIndex={0}>
        {!turns.length && !pending && <div className="chat-empty"><span><MessageSquare size={23} aria-hidden="true" /></span><strong>Start a conversation</strong><p>Choose an assistant and send your first message.</p></div>}
        {turns.map((turn, index) => <Message key={index} turn={turn} />)}
        {pending && <>
          <Message turn={pending} />
          <Message turn={{ role: 'assistant', provider: pending.provider, label: pending.label, content: partial }} streaming />
        </>}
      </div>
      <div className="chat-controls">
        {connecting && <p className="chat-feedback" role="status">Connecting to Jarvis…</p>}
        {error && <p className="form-error" role="alert">{error}</p>}
        {!chatIsDemo && !connecting && !wantToken && !list && <button className="button button-secondary" onClick={() => void connect(token)}>Retry connection</button>}
        {wantToken && <form className="chat-token" onSubmit={(event) => { event.preventDefault(); void connect(enteredToken.trim()) }}>
          <label>Jarvis access token<input type="password" value={enteredToken} onChange={(event) => setEnteredToken(event.target.value)} autoComplete="off" required /></label>
          <button className="button button-primary" disabled={connecting || !enteredToken.trim()}>Connect</button>
        </form>}
        {list && <>
          <div className="chat-provider-row">
            <div className="chat-providers" role="group" aria-label="Reply provider">
              {list.providers.map((item) => {
                const Icon = providerIcon(item.id)
                return <button type="button" key={item.id} aria-pressed={providerId === item.id} disabled={!item.configured || !!pending} onClick={() => pick(item.id)}>
                  <Icon size={16} aria-hidden="true" />{item.label}{!item.configured && <span className="chat-provider-hint">Setup required</span>}
                </button>
              })}
            </div>
            {provider?.model && <span className="chat-model">{provider.model}</span>}
          </div>
          {list.providers.some((item) => !item.configured) && <p className="chat-feedback">Unavailable providers need credentials on the Jarvis server.</p>}
          <form className="chat-composer" onSubmit={(event) => void send(event)}>
            <textarea aria-label="Message" value={prompt} onChange={(event) => setPrompt(event.target.value)} rows={2}
              readOnly={!!pending} placeholder={provider ? `Message ${provider.label}…` : 'Set up a provider to send a message.'} />
            {pending
              ? <button key="stop" type="button" className="button button-secondary chat-send" aria-label="Stop reply" onClick={(event) => { event.preventDefault(); activeRequest.current?.abort() }}><Square size={17} /></button>
              : <button key="send" type="submit" className="button button-primary chat-send" disabled={!canSend} aria-label={provider ? `Send to ${provider.label}` : 'Send message'}><ArrowUp size={20} /></button>}
          </form>
        </>}
        {feedback && <p className="chat-feedback" role="status">{feedback}</p>}
      </div>
    </div>{!quick && inspector}</div>
  </section>
}
