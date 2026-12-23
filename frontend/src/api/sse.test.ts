import { describe, it, expect } from 'vitest'
import { parseSSEBlocks } from './sse'

describe('parseSSEBlocks', () => {
  it('parses a complete event block', () => {
    const { events, rest } = parseSSEBlocks('event: content\ndata: {"delta":"a"}\n\n')
    expect(events).toEqual([{ event: 'content', data: { delta: 'a' } }])
    expect(rest).toBe('')
  })

  it('keeps an incomplete tail in rest', () => {
    const { events, rest } = parseSSEBlocks('event: content\ndata: {"del')
    expect(events).toEqual([])
    expect(rest).toBe('event: content\ndata: {"del')
  })

  it('parses multiple blocks', () => {
    const { events } = parseSSEBlocks(
      'event: reasoning\ndata: {"delta":"想"}\n\nevent: content\ndata: {"delta":"答"}\n\n',
    )
    expect(events.length).toBe(2)
    expect(events[0].event).toBe('reasoning')
    expect(events[1].data.delta).toBe('答')
  })
})
