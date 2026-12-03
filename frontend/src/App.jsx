import { useRef, useState } from 'react'
import './App.css'

const exampleQuestions = [
  'What is the main idea?',
  'How does the author support the argument?',
  'What are the key limitations?',
]
const MAX_PDF_SIZE_BYTES = 25 * 1024 * 1024

function BookIcon({ className = '' }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 24 24"
    >
      <path
        d="M4.75 5.75c2.64-.94 5.06-.7 7.25.72v12c-2.19-1.42-4.61-1.66-7.25-.72v-12Z"
        stroke="currentColor"
        strokeLinejoin="round"
        strokeWidth="1.6"
      />
      <path
        d="M19.25 5.75c-2.64-.94-5.06-.7-7.25.72v12c2.19-1.42 4.61-1.66 7.25-.72v-12Z"
        stroke="currentColor"
        strokeLinejoin="round"
        strokeWidth="1.6"
      />
    </svg>
  )
}

function ArrowIcon({ className = '' }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 20 20"
    >
      <path
        d="M4.25 10h11.5m-4.75-4.75L15.75 10 11 14.75"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.7"
      />
    </svg>
  )
}

function UploadIcon({ className = '' }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 24 24"
    >
      <path
        d="M12 15V4m0 0L7.75 8.25M12 4l4.25 4.25M5 14.5v3.25A2.25 2.25 0 0 0 7.25 20h9.5A2.25 2.25 0 0 0 19 17.75V14.5"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.7"
      />
    </svg>
  )
}

function App() {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [citations, setCitations] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selectedFile, setSelectedFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadStatus, setUploadStatus] = useState('')
  const [uploadError, setUploadError] = useState('')
  const fileInputRef = useRef(null)

  function handleFileChange(event) {
    const file = event.target.files?.[0] || null
    setUploadStatus('')
    setUploadError('')

    if (!file) {
      setSelectedFile(null)
      return
    }

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setSelectedFile(null)
      setUploadError('Choose a PDF file.')
      event.target.value = ''
      return
    }

    if (file.size > MAX_PDF_SIZE_BYTES) {
      setSelectedFile(null)
      setUploadError('PDF files must be 25 MB or smaller.')
      event.target.value = ''
      return
    }

    setSelectedFile(file)
  }

  async function uploadPaper(event) {
    event.preventDefault()
    if (!selectedFile || uploading) {
      return
    }

    const formData = new FormData()
    formData.append('file', selectedFile)
    setUploading(true)
    setUploadStatus('')
    setUploadError('')

    try {
      const response = await fetch('/api/upload', {
        method: 'POST',
        body: formData,
      })
      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || `Upload failed with status ${response.status}`)
      }

      setUploadStatus(
        data.pages_loaded > 0 && data.chunks_created > 0
          ? `${data.filename} saved · Library refreshed: ${data.files_loaded} readable PDFs, ${data.pages_loaded} pages, ${data.chunks_created} passages`
          : `${data.filename} was saved, but no searchable text was found. Scanned PDFs need OCR.`,
      )
      setSelectedFile(null)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
      setAnswer('')
      setCitations([])
      setError('')
    } catch (requestError) {
      setUploadError(
        requestError instanceof Error
          ? requestError.message
          : 'Something went wrong while uploading the PDF.',
      )
    } finally {
      setUploading(false)
    }
  }

  async function askQuestion(event) {
    event.preventDefault()
    const submittedQuestion = question.trim()

    if (submittedQuestion.length < 3) {
      return
    }

    setLoading(true)
    setAnswer('')
    setCitations([])
    setError('')

    try {
      const response = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: submittedQuestion, retriever: 'hybrid' }),
      })

      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}`)
      }

      const data = await response.json()
      setAnswer(data.answer)
      setCitations(data.citations)
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'Something went wrong while asking PaperMind.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a aria-label="PaperMind home" className="brand" href="/">
          <span aria-hidden="true" className="brand-mark">
            <BookIcon />
          </span>
          <span className="brand-name">papermind</span>
          <span className="brand-slash">/</span>
          <span className="brand-caption">RESEARCH CONSOLE</span>
        </a>
        <div className="workspace-status">
          <span className="status-dot" />
          <span>LOCAL MODE</span>
          <span className="status-divider">·</span>
          <span>OLLAMA</span>
        </div>
      </header>

      <main className="page-content">
        <section aria-labelledby="page-title" className="page-heading">
          <p className="eyebrow">
            <span>~/papers</span>
            <span aria-hidden="true">/</span>
            <span>ASK YOUR LIBRARY</span>
          </p>
          <h1 id="page-title">
            Research,
            <br />
            <span>without the noise.</span>
          </h1>
          <p className="page-description">
            Upload a paper, ask a question, follow the evidence.
          </p>
        </section>

        <section aria-label="PaperMind workspace" className="workspace">
          <form className="panel upload-card" onSubmit={uploadPaper}>
            <div className="panel-heading">
              <div>
                <p className="section-kicker">01 / LIBRARY</p>
                <h2>Upload a technical paper</h2>
              </div>
              <span className="upload-limit">PDF · 25 MB MAX</span>
            </div>

            <div className="upload-controls">
              <label className="upload-dropzone" htmlFor="paper-upload">
                <input
                  accept=".pdf,application/pdf"
                  className="visually-hidden"
                  id="paper-upload"
                  onChange={handleFileChange}
                  ref={fileInputRef}
                  type="file"
                />
                <span aria-hidden="true" className="upload-file-icon">
                  <UploadIcon />
                </span>
                <span className="upload-copy">
                  <strong>{selectedFile?.name || 'Choose a PDF to add'}</strong>
                  <small>
                    {selectedFile
                      ? `${(selectedFile.size / (1024 * 1024)).toFixed(1)} MB selected`
                      : 'Select a paper from your device'}
                  </small>
                </span>
                <span className="upload-browse">Browse</span>
              </label>
              <button
                className="upload-button"
                disabled={!selectedFile || uploading}
                type="submit"
              >
                {uploading ? 'Indexing…' : 'Upload & index'}
                {uploading ? (
                  <span aria-hidden="true" className="button-spinner" />
                ) : (
                  <ArrowIcon />
                )}
              </button>
            </div>

            <div className="upload-footer">
              <p className="upload-hint">
                Saved locally · Index rebuilt from your PDF library
              </p>
              {uploadStatus && (
                <p className="upload-feedback upload-success" role="status">
                  {uploadStatus}
                </p>
              )}
              {uploadError && (
                <p className="upload-feedback upload-failure" role="alert">
                  {uploadError}
                </p>
              )}
            </div>
          </form>

          <form className="panel question-card" onSubmit={askQuestion}>
            <div className="panel-heading question-heading">
              <div>
                <p className="section-kicker">02 / CHAT WITH YOUR LIBRARY</p>
                <h2>What do you want to know?</h2>
              </div>
              <span className="search-mode">
                <span className="search-mode-dot" />
                VECTOR · TOP 5
              </span>
            </div>

            <label className="visually-hidden" htmlFor="question">
              Your question
            </label>
            <textarea
              autoComplete="off"
              id="question"
              minLength={3}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="e.g. What is the central claim of this paper?"
              rows="4"
              value={question}
            />

            <div className="question-suggestions">
              <span className="suggestion-label">TRY</span>
              {exampleQuestions.map((example) => (
                <button
                  className="suggestion-chip"
                  key={example}
                  onClick={() => setQuestion(example)}
                  type="button"
                >
                  {example}
                </button>
              ))}
            </div>

            <div className="question-card-footer">
              <p className="input-hint">Answers include source excerpts.</p>
              <button
                className="submit-button"
                disabled={loading || question.trim().length < 3}
                type="submit"
              >
                <span>{loading ? 'Thinking…' : 'Ask question'}</span>
                {loading ? (
                  <span aria-hidden="true" className="button-spinner" />
                ) : (
                  <ArrowIcon className="button-arrow" />
                )}
              </button>
            </div>
          </form>

          <section aria-live="polite" className="response-area">
            {loading ? (
              <div className="panel response-card loading-card">
                <span aria-hidden="true" className="loading-orbit" />
                <div>
                  <p className="section-kicker">RETRIEVAL IN PROGRESS</p>
                  <h2>Searching your library…</h2>
                </div>
              </div>
            ) : error ? (
              <div className="panel response-card error-card" role="alert">
                <span className="error-mark">!</span>
                <div>
                  <p className="section-kicker">REQUEST FAILED</p>
                  <h2>{error}</h2>
                  <p>Check that the backend is running and the library is indexed.</p>
                </div>
              </div>
            ) : answer ? (
              <article className="panel response-card answer-card">
                <div className="answer-heading">
                  <div>
                    <p className="section-kicker">03 / RESPONSE</p>
                    <h2>Answer</h2>
                  </div>
                  <span className="answer-source-count">
                    {String(citations.length).padStart(2, '0')} SOURCES
                  </span>
                </div>
                <p className="answer-copy">{answer}</p>
                {citations.length > 0 && (
                  <div className="citation-section">
                    <p className="citation-heading">// SOURCE EXCERPTS</p>
                    <div className="citation-list">
                      {citations.map((citation, index) => (
                        <article
                          className="citation-card"
                          key={`${citation.source}-${citation.page ?? index}`}
                        >
                          <div className="citation-meta">
                            <strong>{citation.source}</strong>
                            {citation.page !== null && citation.page !== undefined && (
                              <span className="citation-page">
                                PAGE {citation.page + 1}
                              </span>
                            )}
                          </div>
                          <p>{citation.excerpt}</p>
                        </article>
                      ))}
                    </div>
                  </div>
                )}
              </article>
            ) : (
              <div className="panel response-card empty-state">
                <p className="empty-command">
                  <span aria-hidden="true">$</span> papermind query
                </p>
                <p className="empty-copy">
                  Upload a PDF, then ask a question to get started.
                </p>
              </div>
            )}
          </section>
        </section>

        <footer className="page-footer">
          <span>LOCAL INFERENCE</span>
          <span>OLLAMA</span>
          <span>CHROMA VECTOR STORE</span>
        </footer>
      </main>
    </div>
  )
}

export default App
