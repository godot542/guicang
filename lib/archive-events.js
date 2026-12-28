import fs from 'node:fs'
import path from 'node:path'
import { createHash } from 'node:crypto'

const LOCAL_TIME_ZONE = 'Asia/Shanghai'
const SESSION_ARCHIVE = path.join('归藏', 'L4', 'sessions')
const formatters = new Map()

export function archiveDate(time = Date.now(), timeZone = LOCAL_TIME_ZONE) {
  if (!formatters.has(timeZone)) formatters.set(timeZone, new Intl.DateTimeFormat('en-CA', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
  }))
  const parts = Object.fromEntries(formatters.get(timeZone).formatToParts(new Date(time)).map(({ type, value }) => [type, value]))
  return `${parts.year}-${parts.month}-${parts.day}`
}

function validId(value) {
  return typeof value === 'string' && value.length > 0 && value.length <= 128 && !/[\x00-\x1f]/.test(value)
}

export function normalizeArchiveEvent(session, event) {
  if (!validId(session?.id) || session.header?.delegationDepth > 0) return null
  const role = event?.type === 'user/message' ? 'user' : event?.type === 'assistant/message' ? 'assistant' : null
  if (!role) return null
  const message = role === 'assistant' ? event.data?.message : event.data
  const sourceKind = message?.source?.kind
  if (message?.role !== role || !validId(message.id) || sourceKind !== (role === 'user' ? 'user' : 'model')) return null
  const text = Array.isArray(message.content) ? message.content
    .filter(block => block?.type === 'text' && typeof block.text === 'string')
    .map(block => block.text).join('') : ''
  if (!text.trim() || typeof event.time !== 'number') return null
  const instant = new Date(event.time)
  if (!Number.isFinite(instant.getTime()) || !Number.isSafeInteger(event.seq) || event.seq < 0) return null
  return {
    session_id: session.id,
    message_id: message.id,
    role,
    occurred_at: instant.toISOString(),
    text,
    seq: event.seq,
    source_kind: sourceKind,
  }
}

export function sessionArchiveDirectory(root, sessionId) {
  if (!validId(sessionId)) return null
  const key = createHash('sha256').update(sessionId).digest('hex')
  return path.join(root, SESSION_ARCHIVE, key)
}

                                                                    
export function listArchiveEventFiles(root) {
  const base = path.join(root, SESSION_ARCHIVE)
  if (!fs.existsSync(base)) return []
  return fs.readdirSync(base, { withFileTypes: true })
    .filter(item => item.isDirectory() && /^[a-f0-9]{64}$/.test(item.name))
    .flatMap(item => {
      const dir = path.join(base, item.name)
      return fs.readdirSync(dir, { withFileTypes: true })
        .filter(file => file.isFile() && /^\d{4}-\d{2}-\d{2}\.jsonl$/.test(file.name))
        .map(file => path.join(dir, file.name))
    }).sort()
}

export function readArchiveEntries(file, sessionId) {
  const entries = new Map()
  for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
    if (!line.trim()) continue
    try {
      const entry = JSON.parse(line)
      if (validId(entry.session_id) && validId(entry.message_id) &&
        (entry.role === 'user' || entry.role === 'assistant') &&
        entry.source_kind === (entry.role === 'user' ? 'user' : 'model') &&
        typeof entry.text === 'string' && entry.text.trim() &&
        typeof entry.occurred_at === 'string' && Number.isFinite(Date.parse(entry.occurred_at)) &&
        Number.isSafeInteger(entry.seq) && entry.seq >= 0 &&
        (!sessionId || entry.session_id === sessionId)) {
        const id = `${entry.session_id}\0${entry.message_id}`
        if (!entries.has(id)) entries.set(id, entry)
      }
    } catch {                                                           }
  }
  return [...entries.values()]
}

export function createSessionArchive(root, timeZone = LOCAL_TIME_ZONE) {
  archiveDate(Date.now(), timeZone)
  const seenFiles = new Map()
  return entry => {
    const dir = sessionArchiveDirectory(root, entry.session_id)
    const file = path.join(dir, archiveDate(entry.occurred_at, timeZone) + '.jsonl')
    fs.mkdirSync(dir, { recursive: true })
    let stat
    try { stat = fs.statSync(file) } catch (error) { if (error.code !== 'ENOENT') throw error }
    let known = seenFiles.get(file)
    if (!known || known.size !== stat?.size || known.mtime !== stat?.mtimeMs) {
      known = { ids: new Set(stat ? readArchiveEntries(file, entry.session_id).map(item => item.message_id) : []) }
    }
    if (known.ids.has(entry.message_id)) return file
                                                                                   
    let prefix = ''
    if (stat?.size) {
      const fd = fs.openSync(file, 'r')
      try {
        const byte = Buffer.alloc(1)
        if (fs.readSync(fd, byte, 0, 1, stat.size - 1) && byte[0] !== 10) prefix = '\n'
      } finally { fs.closeSync(fd) }
    }
    fs.appendFileSync(file, prefix + JSON.stringify(entry) + '\n', { encoding: 'utf8', flush: true })
    stat = fs.statSync(file)
    known.ids.add(entry.message_id)
    known.size = stat.size
    known.mtime = stat.mtimeMs
    seenFiles.delete(file)
    seenFiles.set(file, known)
    if (seenFiles.size > 32) seenFiles.delete(seenFiles.keys().next().value)
    return file
  }
}
