import { useCallback, useEffect, useRef, useState } from 'react'
import { ask, deleteDoc, listDocs, setToken, uploadDoc } from './api'
import type { Answer, Doc, User } from './api'

type Props = { user: User; onLogout: () => void }

export default function Dashboard({ user, onLogout }: Props) {
  const [docs, setDocs] = useState<Doc[]>([])
  const [uploading, setUploading] = useState(false)
  const [docError, setDocError] = useState('')
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [askError, setAskError] = useState('')
  const fileInput = useRef<HTMLInputElement>(null)

  const refresh = useCallback(async () => {
    try {
      setDocs(await listDocs())
    } catch (err) {
      setDocError(err instanceof Error ? err.message : 'Could not load documents')
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setDocError('')
    setUploading(true)
    try {
      await uploadDoc(file)
      await refresh()
    } catch (err) {
      setDocError(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setUploading(false)
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  async function onDelete(doc: Doc) {
    if (!window.confirm(`Delete ${doc.filename}?`)) return
    setDocError('')
    try {
      await deleteDoc(doc.doc_id)
      await refresh()
    } catch (err) {
      setDocError(err instanceof Error ? err.message : 'Delete failed')
    }
  }

  async function onAsk(e: React.FormEvent) {
    e.preventDefault()
    if (!question.trim()) return
    setAskError('')
    setAnswer(null)
    setAsking(true)
    try {
      setAnswer(await ask(question.trim()))
    } catch (err) {
      setAskError(err instanceof Error ? err.message : 'Question failed')
    } finally {
      setAsking(false)
    }
  }

  function logout() {
    setToken(null)
    onLogout()
  }

  return (
    <div className="min-h-screen">
      <header className="glass mx-auto mt-4 flex max-w-5xl items-center justify-between !rounded-full px-6 py-3">
        <h1 className="text-lg font-semibold tracking-tight text-white">OpenRAG</h1>
        <div className="flex items-center gap-4 text-sm">
          <span className="text-white/75">
            Signed in as <strong>{user.username}</strong>
          </span>
          <button onClick={logout} className="btn-glass">
            Log out
          </button>
        </div>
      </header>

      <main className="mx-auto grid max-w-5xl gap-6 p-6 md:grid-cols-[320px_1fr]">
        <section className="glass p-6">
          <h2 className="font-semibold text-white">Your documents</h2>
          <label className="mt-3 block">
            <span className="sr-only">Upload a document</span>
            <input
              ref={fileInput}
              type="file"
              accept=".txt,.md,.pdf"
              onChange={onUpload}
              disabled={uploading}
              className="block w-full text-sm text-white/75 file:mr-3 file:cursor-pointer file:rounded-full file:border-0 file:bg-gradient-to-br file:from-indigo-400 file:to-fuchsia-400 file:px-4 file:py-2 file:font-semibold file:text-white file:shadow-lg hover:file:brightness-110"
            />
          </label>
          <p className="mt-1 text-xs text-white/60">.txt, .md or .pdf, up to 10 MB.</p>
          {uploading && <p className="mt-2 text-sm text-white/75">Uploading and indexing...</p>}
          {docError && (
            <p role="alert" className="alert-glass mt-3">
              {docError}
            </p>
          )}

          <ul className="mt-4 divide-y divide-white/10">
            {docs.length === 0 && <li className="py-2 text-sm text-white/60">No documents yet.</li>}
            {docs.map((d) => (
              <li key={d.doc_id} className="flex items-center justify-between gap-2 py-2 text-sm">
                <span className="min-w-0">
                  <span className="block truncate font-medium text-white">{d.filename}</span>
                  <span className="text-xs text-white/60">{d.chunks} {d.chunks === 1 ? 'chunk' : 'chunks'}</span>
                </span>
                <button
                  onClick={() => onDelete(d)}
                  className="btn-danger shrink-0"
                >
                  Delete
                </button>
              </li>
            ))}
          </ul>
        </section>

        <section className="glass p-6">
          <h2 className="font-semibold text-white">Ask your documents</h2>
          <form onSubmit={onAsk} className="mt-3 flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g. How do I reset a locked account?"
              aria-label="Question"
              className="field min-w-0 flex-1"
            />
            <button
              type="submit"
              disabled={asking || docs.length === 0}
              className="btn-liquid"
            >
              {asking ? 'Thinking...' : 'Ask'}
            </button>
          </form>
          {docs.length === 0 && (
            <p className="mt-2 text-sm text-white/60">Upload a document first.</p>
          )}

          {askError && (
            <p role="alert" className="alert-glass mt-4">
              {askError}
            </p>
          )}

          {answer && (
            <div
              className={`mt-4 rounded-2xl border p-4 backdrop-blur-md ${
                answer.grounded
                  ? 'border-emerald-300/40 bg-emerald-400/15'
                  : 'border-amber-300/40 bg-amber-400/15'
              }`}
            >
              <p className="whitespace-pre-wrap text-white">{answer.answer}</p>
              {answer.grounded ? (
                <div className="mt-3 text-sm text-white/75">
                  <p className="font-medium">Sources</p>
                  <ul className="mt-1 list-inside list-disc">
                    {answer.sources.map((s) => (
                      <li key={`${s.doc_id}-${s.chunk_index}`}>
                        [{s.n}] {s.filename} (chunk {s.chunk_index})
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="mt-2 text-xs text-amber-100">
                  Not grounded: nothing in your documents was close enough to answer this.
                </p>
              )}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}