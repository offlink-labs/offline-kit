import {execFileSync} from 'node:child_process'
import {createCipheriv, createDecipheriv, randomBytes} from 'node:crypto'
import {existsSync, readFileSync, writeFileSync, mkdirSync} from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'

const files = ['daily.csv', 'weekly.csv', 'rolling-14-days.csv']
const header = 'date_utc,views,unique_visitors,clones,unique_cloners'
const valid = n => Number.isSafeInteger(n) && n >= 0

export function merge(previous, views, clones, cutoff = '') {
  const rows = new Map()
  if (previous) {
    const [first, ...lines] = previous.trimEnd().split('\n')
    if (first !== header) throw Error('Unknown CSV format')
    for (const line of lines) rows.set(line.split(',')[0], line)
  }
  for (const [data, offset] of [[views, 1], [clones, 3]]) {
    for (const {timestamp, count, uniques} of data) {
      const day = new Date(timestamp).toISOString().slice(0,10)
      if (!valid(count) || !valid(uniques) || uniques > count) throw Error('Invalid traffic')
      // The oldest interval can be truncated by GitHub's sliding window.
      const row = rows.get(day)?.split(',') ?? [day, '', '', '', '']
      if (day < cutoff && row[offset] !== '') continue
      row[offset] = count
      row[offset+1] = uniques
      rows.set(day, row.join(','))
    }
  }
  return [header, ...Array.from(rows.values()).sort(), ''].join('\n')
}

export function seal(data, key) {
  const iv = randomBytes(12)
  const cipher = createCipheriv('aes-256-gcm', key, iv)
  const body = Buffer.concat([cipher.update(JSON.stringify(data)), cipher.final()])
  return Buffer.concat([iv, cipher.getAuthTag(), body])
}

export function open(bytes, key) {
  const cipher = createDecipheriv('aes-256-gcm', key, bytes.subarray(0,12))
  cipher.setAuthTag(bytes.subarray(12,28))
  return JSON.parse(Buffer.concat([cipher.update(bytes.subarray(28)), cipher.final()]))
}

function collect(history) {
  const api = path => JSON.parse(execFileSync('gh', ['api', '--hostname', 'github.com', path], {encoding:'utf8'}))
  if (api('user').login !== 'arelis-offlink') throw Error('Unexpected GitHub account')
  const now = new Date()
  const date = now.toISOString().slice(0,10)
  const cutoff = new Date(now.getTime() - 13*86400000).toISOString().slice(0,10)
  for (const per of ['day','week']) {
    const get = metric => api('repos/offlink-labs/offline-kit/traffic/'+metric+'?per='+per)
    const v = get('views'), c = get('clones')
    const file = per === 'day' ? files[0] : files[1]
    history[file] = merge(history[file], v.views, c.clones, cutoff)
    if (per === 'day') history[files[2]] = merge(history[files[2]],
      [{...v,timestamp:date}], [{...c,timestamp:date}])
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , mode, archive, out] = process.argv
  if (!['capture','export','snapshot'].includes(mode)) throw Error('Choose capture, export or snapshot')
  const key = Buffer.from(process.env.TRAFFIC_KEY || '', 'hex')
  const history = mode === 'snapshot' || (mode === 'capture' && !existsSync(archive))
    ? {} : open(readFileSync(archive), key)
  if (mode !== 'export') collect(history)
  if (mode === 'capture') writeFileSync(archive, seal(history, key))
  else {
    mkdirSync(out, {recursive:true,mode:0o700})
    for (const file of files) writeFileSync(resolve(out,file), history[file], {mode:0o600})
  }
}
