export async function shortenUrl(originalUrl: string): Promise<string> {
  const token = document.cookie.split('; ')
    .find((cookie) => cookie.startsWith('csrftoken='))
    ?.slice('csrftoken='.length)
  if (!token) {
    throw new Error('Could not start a secure session. Enable cookies and try again.')
  }

  const response = await fetch('/api/urls/', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': token,
    },
    body: JSON.stringify({ original_url: originalUrl }),
  })
  if (!response.ok) {
    throw new Error(`Could not shorten the link (HTTP ${response.status}). Please try again.`)
  }

  let data: unknown
  try {
    data = await response.json()
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error
    throw new Error('The server returned an invalid response. Please try again.')
  }
  if (
    typeof data !== 'object' || data === null ||
    !('short_code' in data) || typeof data.short_code !== 'string' ||
    !/^[0-9a-zA-Z]{1,8}$/.test(data.short_code)
  ) {
    throw new Error('The server returned an invalid short link. Please try again.')
  }

  return new URL(`/s/${data.short_code}`, window.location.origin).href
}
