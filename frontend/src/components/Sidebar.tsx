import { useState } from 'react'
import type { Conversation } from '../api/client'

interface Props {
  conversations: Conversation[]
  activeId: number | null
  onSelect: (id: number) => void
  onCreate: () => void
  onRename: (id: number, title: string) => void
  onDelete: (id: number) => void
  username: string
  onLogout: () => void
}

export function Sidebar({
  conversations,
  activeId,
  onSelect,
  onCreate,
  onRename,
  onDelete,
  username,
  onLogout,
}: Props) {
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editTitle, setEditTitle] = useState('')

  function startEdit(c: Conversation) {
    setEditingId(c.id)
    setEditTitle(c.title)
  }

  function commitEdit() {
    if (editingId !== null) {
      const title = editTitle.trim()
      if (title) onRename(editingId, title)
    }
    setEditingId(null)
  }

  return (
    <aside className="sidebar">
      <button className="new-chat-btn" onClick={onCreate}>
        ＋ 新建对话
      </button>
      <div className="conversation-list">
        {conversations.map((c) => (
          <div
            key={c.id}
            className={`conversation-item ${c.id === activeId ? 'active' : ''}`}
            onClick={() => onSelect(c.id)}
          >
            {editingId === c.id ? (
              <input
                className="rename-input"
                value={editTitle}
                autoFocus
                onChange={(e) => setEditTitle(e.target.value)}
                onBlur={commitEdit}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') commitEdit()
                  if (e.key === 'Escape') setEditingId(null)
                }}
                onClick={(e) => e.stopPropagation()}
              />
            ) : (
              <span className="conversation-title">{c.title}</span>
            )}
            <span className="conversation-actions" onClick={(e) => e.stopPropagation()}>
              <button title="重命名" onClick={() => startEdit(c)}>
                ✎
              </button>
              <button title="删除" onClick={() => onDelete(c.id)}>
                🗑
              </button>
            </span>
          </div>
        ))}
      </div>
      <div className="sidebar-footer">
        <span className="username">{username}</span>
        <button className="link-btn" onClick={onLogout}>
          退出登录
        </button>
      </div>
    </aside>
  )
}
