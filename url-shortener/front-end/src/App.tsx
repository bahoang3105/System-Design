import { useRef, useState, type SubmitEvent } from 'react'
import './App.css'

function App() {
  const [url, setUrl] = useState('')
  const [shortUrl, setShortUrl] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [copied, setCopied] = useState(false)
  const copyRequest = useRef(0)

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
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

    setShortUrl(`https://shortly.example/${crypto.randomUUID().slice(0, 8)}`)
    setUrl('')
    setCopied(false)
    setNotice('Preview created.')
  }

  async function copyLink() {
    const request = ++copyRequest.current
    setCopied(false)
    setError('')
    setNotice('')
    try {
      if (!navigator.clipboard) {
        setError('Clipboard is unavailable. Select and copy the preview URL manually.')
        return
      }
      await navigator.clipboard.writeText(shortUrl)
      if (request !== copyRequest.current) return
      setError('')
      setCopied(true)
      setNotice('Preview copied.')
    } catch {
      if (request !== copyRequest.current) return
      setError('Could not copy the preview URL. Select and copy it manually.')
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
        <form onSubmit={handleSubmit} noValidate>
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
            />
            <button type="submit">Shorten link</button>
          </div>
        </form>
        {shortUrl && (
          <section className="result" aria-label="Short link preview">
            <output aria-label="Short link">{shortUrl}</output>
            <button
              className="copy-button"
              type="button"
              onClick={() => { void copyLink() }}
              aria-label={`${copied ? 'Copy again' : 'Copy preview'}: ${shortUrl}`}
            >
              {copied ? 'Copied' : 'Copy preview'}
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
