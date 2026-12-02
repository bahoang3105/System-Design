import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('URL shortener preview', () => {
  it('shows only the form before a result exists', () => {
    render(<App />)
    expect(screen.queryByText("Demo only. Preview links won't redirect yet.")).toBeNull()
    expect(screen.getAllByRole('heading')).toHaveLength(1)
    expect(screen.getAllByRole('button')).toHaveLength(1)
    expect(screen.queryByRole('region', { name: 'Short link preview' })).toBeNull()
    expect(screen.queryByRole('navigation')).toBeNull()
    expect(screen.queryByRole('contentinfo')).toBeNull()
  })

  it('rejects empty and malformed URLs without creating a preview', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    expect(screen.getByRole('alert').textContent).toContain('Enter a complete URL')
    await user.type(screen.getByLabelText('Your long link'), 'not-a-url')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    expect(screen.getByRole('alert').textContent).toContain('Enter a complete URL')
    expect(screen.queryByRole('button', { name: /Copy preview:/ })).toBeNull()
  })

  it('rejects executable URL protocols', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByLabelText('Your long link'), 'javascript:alert(1)')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    expect(screen.getByRole('alert').textContent).toContain('https:// or http://')
    expect(screen.queryByRole('button', { name: /Copy preview:/ })).toBeNull()
  })

  it('creates a preview and clears the input', async () => {
    const user = userEvent.setup()
    render(<App />)
    const input = screen.getByLabelText<HTMLInputElement>('Your long link')
    await user.type(input, 'https://example.com/a-long-path?source=test')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    expect(input.value).toBe('')
    expect(screen.getByRole('region', { name: 'Short link preview' })).toBeTruthy()
    expect(screen.getByLabelText('Short link').textContent).toMatch(/^https:\/\/shortly\.example\//)
    expect(screen.getByText('Preview created.')).toBeTruthy()
    expect(screen.getByRole('button', { name: /Copy preview: https:\/\/shortly\.example\// })).toBeTruthy()
  })

  it('replaces the previous result, resets copy feedback, and accepts HTTP URLs', async () => {
    const user = userEvent.setup()
    render(<App />)
    await user.type(screen.getByLabelText('Your long link'), 'http://example.com/first')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    const firstPreview = screen.getByLabelText('Short link').textContent
    await user.click(screen.getByRole('button', { name: /Copy preview:/ }))
    await user.type(screen.getByLabelText('Your long link'), 'http://example.com/second')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    expect(screen.getAllByRole('region', { name: 'Short link preview' })).toHaveLength(1)
    expect(screen.getByLabelText('Short link').textContent).not.toBe(firstPreview)
    expect(screen.getByRole('button', { name: /Copy preview:/ })).toBeTruthy()
    expect(screen.queryByText('Copied')).toBeNull()
  })

  it('copies a preview and displays confirmation', async () => {
    const user = userEvent.setup()
    const write = vi.spyOn(navigator.clipboard, 'writeText')
    render(<App />)
    await user.type(screen.getByLabelText('Your long link'), 'https://example.com')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    await user.click(screen.getByRole('button', { name: /Copy preview:/ }))
    expect(write).toHaveBeenCalledWith(expect.stringMatching(/^https:\/\/shortly\.example\/[a-f0-9]{8}$/))
    expect(screen.getByText('Copied')).toBeTruthy()
    expect(screen.getByText('Preview copied.')).toBeTruthy()
  })

  it('reports clipboard permission errors instead of claiming success', async () => {
    const user = userEvent.setup()
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new DOMException('Denied', 'NotAllowedError'))
    render(<App />)
    await user.type(screen.getByLabelText('Your long link'), 'https://example.com')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    await user.click(screen.getByRole('button', { name: /Copy preview:/ }))
    expect(screen.getByRole('alert').textContent).toContain('Could not copy')
    expect(screen.queryByText('Copied')).toBeNull()
  })

  it.each(['resolve', 'reject'])('ignores a stale copy that finishes with %s after a new preview', async (outcome) => {
    const user = userEvent.setup()
    let finishCopy!: () => void
    vi.spyOn(navigator.clipboard, 'writeText').mockImplementationOnce(() =>
      new Promise<void>((resolve, reject) => {
        finishCopy = outcome === 'resolve'
          ? resolve
          : () => reject(new DOMException('Denied', 'NotAllowedError'))
      }),
    )
    render(<App />)
    await user.type(screen.getByLabelText('Your long link'), 'https://example.com/first')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    await user.click(screen.getByRole('button', { name: /Copy preview:/ }))
    await user.type(screen.getByLabelText('Your long link'), 'https://example.com/second')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))

    await act(async () => { finishCopy() })

    expect(screen.queryByText('Copied')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByText('Preview created.')).toBeTruthy()
  })

  it('clears successful copy feedback when a retry fails', async () => {
    const user = userEvent.setup()
    vi.spyOn(navigator.clipboard, 'writeText')
      .mockResolvedValueOnce()
      .mockRejectedValueOnce(new DOMException('Denied', 'NotAllowedError'))
    render(<App />)
    await user.type(screen.getByLabelText('Your long link'), 'https://example.com')
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    await user.click(screen.getByRole('button', { name: /Copy preview:/ }))
    expect(screen.getByText('Copied')).toBeTruthy()

    await user.click(screen.getByRole('button', { name: /Copy again:/ }))

    expect(screen.queryByText('Copied')).toBeNull()
    expect(screen.getByRole('alert').textContent).toContain('Could not copy')
    expect(screen.getByRole('button', { name: /Copy preview:/ })).toBeTruthy()
  })
})
