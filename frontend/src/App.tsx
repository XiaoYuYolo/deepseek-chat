import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ApiError,
  createConversation,
  deleteConversation,
  fetchMe,
  getToken,
  listConversations,
  listMessages,
  setToken,
  updateConversation,
  type Conversation,
  type Message,
  type User,
} from './api/client'
import { streamChat } from './api/sse'
import { AuthPage } from './components/AuthPage'
import { ChatArea } from './components/ChatArea'
import { Composer } from './components/Composer'
import { Sidebar } from './components/Sidebar'

interface StreamingState {
  content: string
  reasoning: string
  annotations: Message['annotations']
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(Boolean(getToken()))
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<number | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [streamingMsg, setStreamingMsg] = useState<StreamingState | null>(null)
  const [streaming, setStreaming] = useState(false)
  const [model, setModel] = useState('deepseek-flash')
  const [thinking, setThinking] = useState(false)
  const [webSearch, setWebSearch] = useState(false)
  const [error, setError] = useState('')
  const abortRef = useRef<AbortController | null>(null)
  const activeIdRef = useRef<number | null>(null)
  activeIdRef.current = activeId

  useEffect(() => {
    if (!getToken()) return
    fetchMe()
      .then((u) => {
        setUser(u)
      })
      .catch(() => setToken(null))
      .finally(() => setChecking(false))
  }, [])

  const loadMessages = useCallback(async (id: number) => {
    const list = await listMessages(id)
    setMessages(list)
  }, [])

  useEffect(() => {
    if (!user) return
    listConversations()
      .then((list) => {
        setConversations(list)
        if (list.length) {
          setActiveId(list[0].id)
          setModel(list[0].model)
          loadMessages(list[0].id)
        }
      })
      .catch((e) => setError(e instanceof Error ? e.message : '加载失败'))
  }, [user, loadMessages])

  async function selectConversation(id: number) {
    if (streaming) return
    setActiveId(id)
    setError('')
    const conv = conversations.find((c) => c.id === id)
    if (conv) setModel(conv.model)
    try {
      await loadMessages(id)
    } catch (e) {
      setError(e instanceof Error ? e.message : '加载失败')
    }
  }

  async function newConversation() {
    if (streaming) return
    try {
      const conv = await createConversation()
      setConversations((prev) => [conv, ...prev])
      setActiveId(conv.id)
      setMessages([])
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : '创建失败')
    }
  }

  async function renameConversation(id: number, title: string) {
    try {
      const updated = await updateConversation(id, { title })
      setConversations((prev) => prev.map((c) => (c.id === id ? updated : c)))
    } catch (e) {
      setError(e instanceof Error ? e.message : '重命名失败')
    }
  }

  async function removeConversation(id: number) {
    if (!window.confirm('确定删除该会话及其全部消息？')) return
    try {
      await deleteConversation(id)
      const rest = conversations.filter((c) => c.id !== id)
      setConversations(rest)
      if (id === activeId) {
        if (rest.length) {
          setActiveId(rest[0].id)
          setModel(rest[0].model)
          loadMessages(rest[0].id)
        } else {
          setActiveId(null)
          setMessages([])
        }
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '删除失败')
    }
  }

  async function changeModel(next: string) {
    setModel(next)
    if (next !== 'deepseek-flash') setWebSearch(false)
    if (activeId) {
      try {
        const updated = await updateConversation(activeId, { model: next })
        setConversations((prev) => prev.map((c) => (c.id === activeId ? updated : c)))
      } catch (e) {
        setError(e instanceof Error ? e.message : '切换模型失败')
      }
    }
  }

  async function send(content: string) {
    let convId: number
    setError('')
    if (!activeId) {
      try {
        const conv = await createConversation()
        setConversations((prev) => [conv, ...prev])
        setActiveId(conv.id)
        setMessages([])
        convId = conv.id
      } catch (e) {
        setError(e instanceof Error ? e.message : '创建会话失败')
        return
      }
    } else {
      convId = activeId
    }
    const userMsg: Message = {
      id: -Date.now(),
      role: 'user',
      content,
      created_at: new Date().toISOString(),
    }
    setMessages((prev) => [...prev, userMsg])
    setStreamingMsg({ content: '', reasoning: '', annotations: null })
    setStreaming(true)
    const controller = new AbortController()
    abortRef.current = controller
    try {
      await streamChat(
        {
          conversation_id: convId,
          content,
          model,
          thinking,
          web_search: webSearch,
        },
        (event, data) => {
          if (event === 'reasoning') {
            setStreamingMsg((prev) => (prev ? { ...prev, reasoning: prev.reasoning + data.delta } : prev))
          } else if (event === 'content') {
            setStreamingMsg((prev) => (prev ? { ...prev, content: prev.content + data.delta } : prev))
          } else if (event === 'annotations') {
            setStreamingMsg((prev) => (prev ? { ...prev, annotations: data.annotations } : prev))
          } else if (event === 'message') {
            setConversations((prev) =>
              prev.map((c) =>
                c.id === convId ? { ...c, title: data.title, model, updated_at: new Date().toISOString() } : c,
              ),
            )
          } else if (event === 'error') {
            setError(data.detail || '生成失败')
          }
        },
        controller.signal,
      )
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) {
        if (e instanceof ApiError && e.status === 401) {
          setToken(null)
          setUser(null)
        } else {
          setError(e instanceof Error ? e.message : '发送失败')
        }
      }
    } finally {
      setStreaming(false)
      setStreamingMsg(null)
      abortRef.current = null
      if (convId && activeIdRef.current === convId) {
        try {
          await loadMessages(convId)
        } catch {
          /* ignore */
        }
      }
    }
  }

  function stop() {
    abortRef.current?.abort()
  }

  function logout() {
    setToken(null)
    setUser(null)
    setConversations([])
    setActiveId(null)
    setMessages([])
  }

  if (checking) return <div className="loading">加载中…</div>
  if (!user) return <AuthPage onSuccess={setUser} />

  const streamMessage: Message | null = streamingMsg
    ? {
        id: -1,
        role: 'assistant',
        content: streamingMsg.content,
        reasoning_content: streamingMsg.reasoning || null,
        annotations: streamingMsg.annotations,
        created_at: new Date().toISOString(),
      }
    : null

  return (
    <div className="layout">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelect={selectConversation}
        onCreate={newConversation}
        onRename={renameConversation}
        onDelete={removeConversation}
        username={user.username}
        onLogout={logout}
      />
      <main className="main">
        {error && (
          <div className="error-banner">
            {error}
            <button onClick={() => setError('')}>×</button>
          </div>
        )}
        <ChatArea messages={messages} streamingMsg={streamMessage} />
        <Composer
          disabled={false}
          streaming={streaming}
          model={model}
          thinking={thinking}
          webSearch={webSearch}
          onModelChange={changeModel}
          onToggleThinking={() => setThinking((v) => !v)}
          onToggleWebSearch={() => setWebSearch((v) => !v)}
          onSend={send}
          onStop={stop}
        />
      </main>
    </div>
  )
}
