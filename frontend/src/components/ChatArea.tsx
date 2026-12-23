import { useEffect, useRef } from 'react'
import type { Message } from '../api/client'
import { MessageBubble } from './MessageBubble'

interface Props {
  messages: Message[]
  streamingMsg: Message | null
}

export function ChatArea({ messages, streamingMsg }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const autoScroll = useRef(true)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const onScroll = () => {
      autoScroll.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
    }
    el.addEventListener('scroll', onScroll)
    return () => el.removeEventListener('scroll', onScroll)
  }, [])

  useEffect(() => {
    if (autoScroll.current) bottomRef.current?.scrollIntoView({ block: 'end' })
  }, [messages, streamingMsg])

  if (!messages.length && !streamingMsg) {
    return (
      <div className="chat-area empty">
        <div className="welcome">
          <div className="welcome-logo">DeepSeek</div>
          <h2>你好，我是 DeepSeek</h2>
          <p>输入问题开始对话。可开启深度思考与联网搜索，或切换模型。</p>
        </div>
      </div>
    )
  }

  return (
    <div className="chat-area" ref={containerRef}>
      <div className="messages">
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {streamingMsg && <MessageBubble message={streamingMsg} streaming />}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
