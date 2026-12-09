import test from 'node:test'
import assert from 'node:assert/strict'
import {merge, open, seal} from '../scripts/traffic.mjs'
const point = (day,count) => ({timestamp:'2026-12-'+day,count,uniques:1})
test('refreshes overlaps, preserves old weeks and distinguishes missing from zero', () => {
  const old = merge('', [point('01',5),point('08',2)], [])
  const next = merge(old,[point('01',1),point('08',4)],[point('08',3)],'2026-12-02')
  assert.deepEqual(next.trim().split('\n').slice(1),['2026-12-01,5,1,,','2026-12-08,4,1,3,1'])
  assert.equal(merge(next,[point('08',4)],[]),next)
  assert.throws(()=>merge(next,[point('08',-1)],[]))
})
test('encrypted history rejects tampering and incorrect keys', () => {
  const key = Buffer.alloc(32), data = {'daily.csv':'example'}
  const bytes = seal(data,key)
  assert.deepEqual(open(bytes,key),data)
  assert.throws(()=>open(bytes,Buffer.alloc(32,1)))
  bytes[30] ^= 1
  assert.throws(()=>open(bytes,key))
})
