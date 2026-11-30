import { useState } from 'react'
import './App.css'

function App() {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [citations, setCitations] = useState([])
  const [loading, setLoading] = useState(false)

  async function askQuestion(event) {
    event.preventDefault()
    setLoading(true)
    setAnswer('')
    setCitations([])

    try {
      const response = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, retriever: 'hybrid' }),
      })

      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}`)
      }

      const data = await response.json()
      setAnswer(data.answer)
      setCitations(data.citations)
    } catch (error) {
      setAnswer(error.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main style={{ maxWidth: '860px', margin: '0 auto', padding: '48px 24px', textAlign: 'left' }}>
      <header>
        <p style={{ textTransform: 'uppercase', letterSpacing: '0.12em', fontSize: '12px' }}>
          RAG Knowledge Assistant
        </p>
        <h1>PaperMind</h1>
      </header>

      <form onSubmit={askQuestion} style={{ display: 'grid', gap: '12px', marginTop: '32px' }}>
        <textarea
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask a question about the indexed documents..."
          rows="4"
          required
          style={{ width: '100%', padding: '14px', boxSizing: 'border-box' }}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? 'Searching...' : 'Ask'}
        </button>
      </form>

      {answer && (
        <section style={{ marginTop: '32px' }}>
          <h2>Answer</h2>
          <p>{answer}</p>
        </section>
      )}

      {citations.length > 0 && (
        <section style={{ marginTop: '24px' }}>
          <h2>Sources</h2>
          <ul>
            {citations.map((citation, index) => (
              <li key={`${citation.source}-${citation.page ?? index}`}>
                <strong>{citation.source}</strong>
                {citation.page !== null && citation.page !== undefined ? `, page ${citation.page + 1}` : ''}
                <p>{citation.excerpt}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  )
}

export default App
