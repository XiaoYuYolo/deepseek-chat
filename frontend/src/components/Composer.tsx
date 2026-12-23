import { useState } from 'react'
import { MODELS } from '../api/client'

export interface SendOptions {
  model: string
  thinking: boolean
  webSearch: boolean
}

interface Props {
  disabled: boolean
  streaming: boolean
  model: string
  thinking: boolean
  webSearch: boolean
  onModelChange: (model: string) => void
  onToggleThinking: () => void
  onToggleWebSearch: () => void
  onSend: (content: string) => void
  onStop: () => void
}

export function Composer({
  disabled,
  streaming,
  model,
  thinking,
  webSearch,
  onModelChange,
  onToggleThinking,
  onToggleWebSearch,
  onSend,
  onStop,
}: Props) {
  const [input, setInput] = useState('')

  function send() {
    const content = input.trim()
    if (!content || disabled || streaming) return
    setInput('')
    onSend(content)
  }

  return (
    <div className="composer-wrap">
      <div className="composer">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="给 DeepSeek 发送消息"
          rows={2}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              send()
            }
          }}
        />
        <div className="composer-bar">
          <div className="toggles">
            <button
              type="button"
              className={`toggle ${thinking ? 'active' : ''}`}
              onClick={onToggleThinking}
            >
              深度思考
            </button>
            <button
              type="button"
              className={`toggle ${webSearch ? 'active' : ''}`}
              onClick={onToggleWebSearch}
              disabled={model !== 'deepseek-flash'}
              title={model !== 'deepseek-flash' ? '联网搜索仅支持 DeepSeek-V4.1-Flash' : undefined}
            >
              联网搜索
            </button>
          </div>
          <div className="composer-right">
            <select value={model} onChange={(e) => onModelChange(e.target.value)} className="model-select">
              {MODELS.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
            {streaming ? (
              <button type="button" className="send-btn stop" onClick={onStop} title="停止生成">
                ■
              </button>
            ) : (
              <button
                type="button"
                className="send-btn"
                onClick={send}
                disabled={disabled || !input.trim()}
                title="发送"
              >
                ↑
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
