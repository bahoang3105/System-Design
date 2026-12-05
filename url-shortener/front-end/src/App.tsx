import { useRef, useState, type SubmitEvent } from 'react'
import { shortenUrl } from './api'
import './App.css'

function App() {
  const [url, setUrl] = useState('')
  const [shortUrl, setShortUrl] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [copied, setCopied] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const submitting = useRef(false)
  const copyRequest = useRef(0)

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting.current) return
    copyRequest.current += 1
    setError('')
    setNotice('')
    const value = url.trim()
    let parsed: URL

    try {
      parsed = new URL(value)
    } catch {
      setError('Enter a complete URL, like https://example.com/your-long-link.')
      return
    }

    if (!['http:', 'https:'].includes(parsed.protocol) || !parsed.hostname) {
      setError('Please use a URL that starts with https:// or http://.')
      return
    }

    submitting.current = true
    setIsSubmitting(true)
    setShortUrl('')
    setCopied(false)
    try {
      const result = await shortenUrl(value)
      setShortUrl(result)
      setUrl('')
      setNotice('Short link created. Expires in 5 minutes.')
    } catch (error) {
      setError(error instanceof TypeError
        ? 'Could not reach the URL shortener. Check your connection and try again.'
        : error instanceof Error ? error.message : 'Could not shorten the link. Please try again.')
    } finally {
      submitting.current = false
      setIsSubmitting(false)
    }
  }

  async function copyLink() {
    const request = ++copyRequest.current
    setCopied(false)
    setError('')
    setNotice('')
    try {
      if (!navigator.clipboard) {
        setError('Clipboard is unavailable. Select and copy the short URL manually.')
        return
      }
      await navigator.clipboard.writeText(shortUrl)
      if (request !== copyRequest.current) return
      setError('')
      setCopied(true)
      setNotice('Short link copied.')
    } catch {
      if (request !== copyRequest.current) return
      setError('Could not copy the short URL. Select and copy it manually.')
    }
  }

  return (
    <>
      <header className="brand">
        <img src="/favicon.svg" alt="" width="32" height="32" />
        <span>shortly.</span>
      </header>
      <main className="shortener">
        <h1>URL shortener</h1>
        <form onSubmit={(event) => { void handleSubmit(event) }} noValidate aria-busy={isSubmitting}>
          <label htmlFor="long-url">Your long link</label>
          <div className="input-row">
            <input
              id="long-url"
              name="url"
              type="url"
              placeholder="https://example.com"
              value={url}
              onChange={(event) => { setUrl(event.target.value); setError('') }}
              aria-invalid={Boolean(error)}
              aria-describedby={error ? 'form-error' : undefined}
              autoComplete="url"
              spellCheck={false}
              required
              disabled={isSubmitting}
            />
            <button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Shortening...' : 'Shorten link'}
            </button>
          </div>
        </form>
        {shortUrl && (
          <section className="result" aria-label="Short link result">
            <output aria-label="Short link">{shortUrl}</output>
            <button
              className="copy-button"
              type="button"
              onClick={() => { void copyLink() }}
              aria-label={`${copied ? 'Copy again' : 'Copy link'}: ${shortUrl}`}
            >
              {copied ? 'Copied' : 'Copy link'}
            </button>
          </section>
        )}
        {error && <p id="form-error" className="error-message" role="alert">{error}</p>}
        <p className="status-message" role="status">{notice}</p>
      </main>
    </>
  )
}

export default App
