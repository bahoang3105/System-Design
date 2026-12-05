import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  let code = 0
  document.cookie = 'csrftoken=test-token; path=/'
  fetchMock.mockReset()
  fetchMock.mockImplementation(async (url) => new Response(JSON.stringify(
    url === '/api/health/' ? { status: 'ok' } : { short_code: `link${++code}` },
  )))
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; max-age=0; path=/'
})

async function submit(user: ReturnType<typeof userEvent.setup>, url = 'https://example.com') {
  await user.type(screen.getByLabelText('Your long link'), url)
  await user.click(screen.getByRole('button', { name: 'Shorten link' }))
}

describe('URL shortener', () => {
  it('shows only the form before a result exists', () => {
    render(<App />)
    expect(screen.getAllByRole('heading')).toHaveLength(1)
    expect(screen.getAllByRole('button')).toHaveLength(1)
    expect(screen.queryByRole('region')).toBeNull()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it.each(['', 'not-a-url', 'javascript:alert(1)'])('rejects invalid URL %s without a request', async (url) => {
    const user = userEvent.setup()
    render(<App />)
    if (url) await user.type(screen.getByLabelText('Your long link'), url)
    await user.click(screen.getByRole('button', { name: 'Shorten link' }))
    expect(screen.getByRole('alert')).toBeTruthy()
    expect(screen.queryByRole('region')).toBeNull()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('posts the trimmed URL with CSRF credentials and displays the server code', async () => {
    const user = userEvent.setup()
    render(<App />)
    await submit(user, ' https://example.com/a-long-path?source=test ')
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/health/', { credentials: 'same-origin' })
    expect(fetchMock).toHaveBeenNthCalledWith(2, '/api/urls/', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': 'test-token' },
      body: JSON.stringify({ original_url: 'https://example.com/a-long-path?source=test' }),
    })
    expect(screen.getByLabelText('Short link').textContent).toBe(`${window.location.origin}/s/link1`)
    expect(screen.getByLabelText<HTMLInputElement>('Your long link').value).toBe('')
    expect(screen.getByText('Short link created. Expires in 5 minutes.')).toBeTruthy()
  })

  it('prevents duplicate submissions while waiting for the server', async () => {
    let finish!: (response: Response) => void
    fetchMock.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve }))
    const user = userEvent.setup()
    render(<App />)
    await submit(user)
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Shortening...' }).disabled).toBe(true)
    expect(screen.getByLabelText<HTMLInputElement>('Your long link').disabled).toBe(true)
    await user.click(screen.getByRole('button', { name: 'Shortening...' }))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    await act(async () => { finish(new Response('{}')) })
    expect(await screen.findByLabelText('Short link')).toBeTruthy()
  })

  it.each(['network', 'health', 'csrf', 'server', 'invalid', 'html'])('reports %s failures and retains the input for retry', async (failure) => {
    if (failure === 'network') fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    if (failure === 'health') fetchMock.mockResolvedValueOnce(new Response('', { status: 502 }))
    if (failure === 'csrf') document.cookie = 'csrftoken=; max-age=0; path=/'
    if (['server', 'invalid', 'html'].includes(failure)) {
      fetchMock.mockResolvedValueOnce(new Response('{}')).mockResolvedValueOnce(
        failure === 'server' ? new Response('', { status: 500 })
          : failure === 'html' ? new Response('<html>Not JSON</html>')
            : new Response('{"short_code":"../bad"}'),
      )
    }
    const user = userEvent.setup()
    render(<App />)
    await submit(user)
    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(screen.getByLabelText<HTMLInputElement>('Your long link').value).toBe('https://example.com')
    expect(screen.queryByRole('region')).toBeNull()
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Shorten link' }).disabled).toBe(false)
  })

  it('replaces the previous result, resets copy feedback, and accepts HTTP URLs', async () => {
    const user = userEvent.setup()
    render(<App />)
    await submit(user, 'http://example.com/first')
    await user.click(screen.getByRole('button', { name: /Copy link:/ }))
    await submit(user, 'http://example.com/second')
    expect(screen.getAllByRole('region')).toHaveLength(1)
    expect(screen.getByLabelText('Short link').textContent).toBe(`${window.location.origin}/s/link2`)
    expect(screen.queryByText('Copied')).toBeNull()
  })

  it('copies the real short link and displays confirmation', async () => {
    const user = userEvent.setup()
    const write = vi.spyOn(navigator.clipboard, 'writeText')
    render(<App />)
    await submit(user)
    await user.click(screen.getByRole('button', { name: /Copy link:/ }))
    expect(write).toHaveBeenCalledWith(`${window.location.origin}/s/link1`)
    expect(screen.getByText('Copied')).toBeTruthy()
    expect(screen.getByText('Short link copied.')).toBeTruthy()
  })

  it('reports clipboard permission errors instead of claiming success', async () => {
    const user = userEvent.setup()
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new DOMException('Denied', 'NotAllowedError'))
    render(<App />)
    await submit(user)
    await user.click(screen.getByRole('button', { name: /Copy link:/ }))
    expect(screen.getByRole('alert').textContent).toContain('Could not copy')
    expect(screen.queryByText('Copied')).toBeNull()
  })

  it.each(['resolve', 'reject'])('ignores a stale copy that finishes with %s after a new link', async (outcome) => {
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
    await submit(user, 'https://example.com/first')
    await user.click(screen.getByRole('button', { name: /Copy link:/ }))
    await submit(user, 'https://example.com/second')
    await act(async () => { finishCopy() })
    expect(screen.queryByText('Copied')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByText('Short link created. Expires in 5 minutes.')).toBeTruthy()
  })

  it('clears successful copy feedback when a retry fails', async () => {
    const user = userEvent.setup()
    vi.spyOn(navigator.clipboard, 'writeText')
      .mockResolvedValueOnce()
      .mockRejectedValueOnce(new DOMException('Denied', 'NotAllowedError'))
    render(<App />)
    await submit(user)
    await user.click(screen.getByRole('button', { name: /Copy link:/ }))
    await user.click(screen.getByRole('button', { name: /Copy again:/ }))
    expect(screen.queryByText('Copied')).toBeNull()
    expect(screen.getByRole('alert').textContent).toContain('Could not copy')
  })
})
