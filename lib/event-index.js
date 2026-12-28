import fs from 'node:fs'
import fsp from 'node:fs/promises'
import path from 'node:path'
import { createHash, randomUUID } from 'node:crypto'

const digest = text => createHash('sha256').update(text).digest('hex')

                                                                           
                                                                    
export function attachEventIndex({ data, archive, persona, world, listFiles, ingest, report }) {
  const pending = new Set(listFiles(archive))
  const checkpointDir = path.join(data, 'dsh-index', digest(JSON.stringify([archive, persona, world])))
  let disposed = false
  let busy = false
  let timer
  let failed = false

  async function sync(file) {
    const stateFile = path.join(checkpointDir, digest(file) + '.json')
    const stat = await fsp.stat(file).catch(error => {
      if (error.code !== 'ENOENT') throw error
    })
    if (!stat) return
    const fileId = `${stat.ino}:${stat.birthtimeMs}`
    const database = await fsp.stat(path.join(data, 'memory.sqlite3')).catch(() => null)
    const databaseId = database && `${database.ino}:${database.birthtimeMs}`
    let offset = 0
    try {
      const prior = JSON.parse(await fsp.readFile(stateFile, 'utf8'))
      if (databaseId && prior.databaseId === databaseId && prior.fileId === fileId && Number.isSafeInteger(prior.offset)
        && prior.offset >= 0 && prior.offset <= stat.size) offset = prior.offset
    } catch {                                               }
    if (offset === stat.size) return
    let position = offset
    let buffer = Buffer.alloc(0)
    let events = []
    let rejected = 0
    async function commit() {
      if (disposed) return
      if (events.length) {
        const result = await ingest(events)
        if (!Number.isInteger(result?.accepted) || !Number.isInteger(result?.duplicates)
          || !Array.isArray(result?.rejected)
          || result.accepted + result.duplicates + result.rejected.length !== events.length) {
          throw new Error('Unexpected archive index acknowledgement')
        }
        rejected += result.rejected.length
        events = []
      }
      await fsp.mkdir(checkpointDir, { recursive: true })
      const temporary = stateFile + '.' + randomUUID() + '.tmp'
      try {
        await fsp.writeFile(temporary, JSON.stringify({ fileId, databaseId, offset: position }), { flag: 'wx' })
        await fsp.rename(temporary, stateFile)
      } finally {
        await fsp.rm(temporary, { force: true })
      }
    }
    for await (const chunk of fs.createReadStream(file, { start: offset, end: stat.size - 1 })) {
      if (disposed) break
      buffer = Buffer.concat([buffer, chunk])
      for (let newline; (newline = buffer.indexOf(10)) !== -1;) {
        const line = buffer.subarray(0, newline).toString('utf8')
        buffer = buffer.subarray(newline + 1)
        position += newline + 1
        if (line.trim()) {
          try {
            const event = JSON.parse(line)
            if (digest(event.session_id) !== path.basename(path.dirname(file))) rejected++
            else events.push(event)
          } catch { rejected++ }
        }
        if (events.length === 64) await commit()
        if (disposed) break
      }
    }
                                                                               
    if (!disposed && position > offset) await commit()
    if (rejected) report(`[归藏记忆] ${rejected} 条归档记录未建索引，原始归档仍保留。`)
  }

  function schedule(delay = 250) {
    if (disposed || busy || timer || !pending.size) return
    timer = setTimeout(async () => {
      timer = undefined
      busy = true
      const file = pending.values().next().value
      pending.delete(file)
      try {
        await sync(file)
        failed = false
      } catch {
        if (!disposed) {
          if (!failed) report('[归藏记忆] 归档索引暂时失败，将从上次位置重试。')
          failed = true
          pending.add(file)
        }
      } finally {
        busy = false
        schedule(failed ? 2500 : 25)
      }
    }, delay)
    timer.unref()
  }
  schedule()
  return {
    enqueue(file) {
      if (!disposed && typeof file === 'string') {
        pending.add(file)
        schedule()
      }
    },
    close() {
      disposed = true
      clearTimeout(timer)
      pending.clear()
    },
  }
}
