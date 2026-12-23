import { useState } from 'react'
import type { Citation, Message, SearchCall } from '../api/client'
import { Markdown } from './Markdown'

interface Props {
  message: Message
  streaming?: boolean
}

function collectSources(toolCalls: Message['server_tool_calls']): SearchCall[] {
  const out: SearchCall[] = []
  if (!toolCalls) return out
  for (const step of toolCalls) {
    for (const call of step.calls || []) {
      if (call.sources?.length || call.page) out.push(call)
    }
  }
  return out
}

function Sources({ citations, toolCalls }: { citations?: Citation[] | null; toolCalls?: Message['server_tool_calls'] }) {
  const sources = collectSources(toolCalls)
  const seen = new Set<string>()
  const links: Array<{ url: string; title: string }> = []
  for (const c of citations || []) {
    const item = c.url_citation
    if (item?.url && !seen.has(item.url)) {
      seen.add(item.url)
      links.push({ url: item.url, title: item.title || item.url })
    }
  }
  for (const call of sources) {
    for (const s of call.sources || []) {
      if (s.url && !seen.has(s.url)) {
        seen.add(s.url)
        links.push({ url: s.url, title: s.title || s.url })
      }
    }
    if (call.page?.url && !seen.has(call.page.url)) {
      seen.add(call.page.url)
      links.push({ url: call.page.url, title: call.page.title || call.page.url })
    }
  }
  if (!links.length) return null
  return (
    <div className="sources">
      <div className="sources-title">参考来源</div>
      <ol>
        {links.slice(0, 12).map((l) => (
          <li key={l.url}>
            <a href={l.url} target="_blank" rel="noreferrer">
              {l.title}
            </a>
          </li>
        ))}
      </ol>
    </div>
  )
}

export function MessageBubble({ message, streaming }: Props) {
  const [copied, setCopied] = useState(false)

  async function copy() {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      /* ignore */
    }
  }

  if (message.role === 'user') {
    return (
      <div className="message-row user">
        <div className="bubble user-bubble">{message.content}</div>
      </div>
    )
  }

  return (
    <div className="message-row assistant">
      <div className="bubble assistant-bubble">
        {message.reasoning_content && (
          <details className="thinking" open={streaming && !message.content}>
            <summary>深度思考{streaming && !message.content ? '中…' : ''}</summary>
            <div className="thinking-content">{message.reasoning_content}</div>
          </details>
        )}
        {message.content ? (
          <Markdown content={message.content} />
        ) : (
          streaming && <span className="typing">正在思考…</span>
        )}
        <Sources citations={message.annotations} toolCalls={message.server_tool_calls} />
        {message.content && (
          <div className="message-actions">
            <button className="link-btn" onClick={copy}>
              {copied ? '已复制' : '复制'}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
