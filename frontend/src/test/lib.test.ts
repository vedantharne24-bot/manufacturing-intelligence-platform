import { checkField, dur, FieldDef, money, n, sig, toError } from '../lib/api'
import { histogram } from '../components/charts'
import { visible } from '../components/JobForm'

const f = (o: Partial<FieldDef>): FieldDef => ({ key: 'k', label: 'K', unit: 'mm', default: 1, min: 0, max: 10, type: 'number', options: [], group: 'g', help: '', optional: false, optimizable: false, exclusive_min: false, ...o })
describe('field rules', () => {
  it.each([['', 'Required.'], ['x', 'Must be a number.'], [-1, 'Must be at least 0 mm.'], [11, 'Must be at most 10 mm.'], [5, null], [Infinity, 'Must be a number.']])('%s', (v, m) => expect(checkField(f({}), v)).toBe(m))
  it('exclusive minimum rejects zero', () => expect(checkField(f({ exclusive_min: true }), 0)).toMatch(/greater than/))
  it('integers', () => expect(checkField(f({ type: 'integer' }), 1.5)).toMatch(/whole/))
  it('optional may be empty', () => expect(checkField(f({ optional: true }), null)).toBeNull())
  it('select', () => expect(checkField(f({ type: 'select', options: [{ value: 'a', label: 'A' }] }), 'b')).not.toBeNull())
})
describe('formatting', () => {
  it('durations change unit', () => { expect(dur(30)).toBe('30 s'); expect(dur(600)).toBe('10 min'); expect(dur(200.46)).toBe('3 min 20.5 s'); expect(dur(3599.99)).toBe('1 h'); expect(dur(20040)).toBe('5 h 34 min'); expect(dur(7200)).toBe('2 h'); expect(dur(null)).toBe('–') })
  it('money keeps two decimals', () => expect(money(12.5)).toBe('INR 12.50'))
  it('missing values never show as zero', () => { expect(n(null)).toBe('–'); expect(sig(undefined)).toBe('–'); expect(n(NaN)).toBe('–') })
})
it('maps API errors to fields', () => {
  const e = toError(422, { detail: { errors: { feed: 'Required.' } } }); expect(e.fields.feed).toBe('Required.')
  expect(toError(422, { detail: [{ loc: ['body', 'job', 'batch_qty'], msg: 'too small' }] }).fields.batch_qty).toBe('too small')
})
it('histogram keeps every record', () => expect(histogram([1, 2, 2, 3, 9], 4).reduce((a, b) => a + b.count, 0)).toBe(5))
it('form follows the chosen option', () => {
  expect(visible('welding', f({ key: 'wire_feed_speed' }), { process: 'GTAW' })).toBe(false)
  expect(visible('sheet_metal', f({ key: 'beam_power' }), { cutting_method: 'shear' })).toBe(false)
  expect(visible('hydraulic_pressing', f({ key: 'form_pressure' }), { operation: 'compaction' })).toBe(true)
})
