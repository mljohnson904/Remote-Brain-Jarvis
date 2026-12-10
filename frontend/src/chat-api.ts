const apiUrl = (import.meta.env.VITE_API_URL ?? '').replace(/\/+$/, '')

export const chatIsDemo = import.meta.env.VITE_CHAT_MODE !== 'api'

export interface ChatProvider {
  id: string
  label: string
  model: string
  configured: boolean
}

export interface ProviderList {
  default: string
  providers: ChatProvider[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export class ChatApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

async function request(path: string, token = '', init?: RequestInit) {
  const headers = new Headers(init?.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  let response: Response
  try {
    response = await fetch(`${apiUrl}/api/${path}`, { ...init, headers })
  } catch (error) {
    if (init?.signal?.aborted) throw error
    throw new Error('Could not reach the Jarvis backend. Check the API URL and whether the server is running.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const fallback = response.status === 401 ? 'The Jarvis access token is missing or invalid.' : `Jarvis returned HTTP ${response.status}.`
    throw new ChatApiError(typeof body?.message === 'string' ? body.message : typeof body?.detail === 'string' ? body.detail : fallback, response.status)
  }
  return response
}

export async function readHealth() {
  const data = await (await request('health')).json()
  if (typeof data.auth_required !== 'boolean') throw new Error('The API health response is missing its auth setting.')
  return data as { auth_required: boolean }
}

export async function readProviders(token: string): Promise<ProviderList> {
  const data = await (await request('providers', token)).json()
  if (typeof data.default !== 'string' || !Array.isArray(data.providers) || data.providers.some((p: ChatProvider) =>
    !p || typeof p.id !== 'string' || typeof p.label !== 'string' || typeof p.model !== 'string' || typeof p.configured !== 'boolean'
  )) throw new Error('The backend returned an invalid providers list.')
  return data
}

export async function streamChat(options: {
  provider: string
  token: string
  messages: ChatMessage[]
  signal: AbortSignal
  onText: (text: string) => void
  onContext: (files: string[]) => void
}): Promise<{ provider: string; model: string; tokens?: number }> {
  const response = await request('chat', options.token, {
    method: 'POST',
    signal: options.signal,
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({ provider: options.provider, messages: options.messages }),
  })
  if (!response.body || !response.headers.get('content-type')?.includes('text/event-stream')) {
    throw new Error('The backend did not return a chat stream.')
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += value
      let boundary = /\r?\n\r?\n/.exec(buffer)
      while (boundary) {
        const raw = buffer.slice(0, boundary.index)
        buffer = buffer.slice(boundary.index + boundary[0].length)
        const event = raw.match(/^event: ?([^\r\n]+)/m)?.[1]
        const dataLines = [...raw.matchAll(/^data: ?([^\r\n]*)/gm)].map((match) => match[1])
        if (dataLines.length) {
          const data = JSON.parse(dataLines.join('\n'))
          if (event === 'text' && typeof data.text === 'string') options.onText(data.text)
          if (event === 'context' && Array.isArray(data.files)) options.onContext(data.files.filter((file: unknown) => typeof file === 'string'))
          if (event === 'error') throw new Error(typeof data.message === 'string' ? data.message : 'The assistant could not finish the reply.')
          if (event === 'done') {
            const provider = typeof data.provider === 'string' ? data.provider : response.headers.get('X-Jarvis-Provider') ?? options.provider
            const counts = [data.usage?.input_tokens, data.usage?.output_tokens].filter((count) => Number.isSafeInteger(count) && count >= 0)
            const tokens = counts.length ? counts.reduce((sum, count) => sum + count, 0) : undefined
            return { provider, model: typeof data.model === 'string' ? data.model : '', tokens }
          }
        }
        boundary = /\r?\n\r?\n/.exec(buffer)
      }
    }
    throw new Error('The connection closed before the reply finished. Your message is ready to retry.')
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
