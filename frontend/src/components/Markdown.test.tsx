import { describe, it, expect } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { Markdown } from './Markdown'

describe('Markdown', () => {
  it('renders headings, lists and code blocks', () => {
    const html = renderToStaticMarkup(
      <Markdown content={'# 标题\n\n- 一\n- 二\n\n```js\nconst a = 1\n```'} />,
    )
    expect(html).toContain('<h1')
    expect(html).toContain('<li')
    expect(html).toContain('hljs')
  })

  it('renders unclosed code fence without throwing', () => {
    const html = renderToStaticMarkup(<Markdown content={'说明\n\n```python\nprint(1)'} />)
    expect(html).toContain('<pre')
  })

  it('does not render raw html', () => {
    const html = renderToStaticMarkup(<Markdown content={'<script>alert(1)</script>'} />)
    expect(html).not.toContain('<script>')
  })
})
