export const names = [
  'Comforting',
  'Motivating',
  'Satisfying',
  'Refreshing',
  'Invigorating',
]
export const fields = [
  ['Pine Tree', 'Bamboo', 'Dandelion'],
  ['Rose', 'Spider', 'Mushroom', 'Stump'],
  ['Pineapple', 'Sunflower', 'Pumpkin'],
  ['Blue Flower', 'Coconut', 'Strawberry'],
  ['Pepper', 'Clover', 'Cactus', 'Mountain Top'],
]
export const pots = [
  'Hydroponic',
  'Heat-Treated',
  'Petal',
  'Tacky',
  'Pesticide',
  'Planter of Plenty',
  'Blue Clay',
  'Red Clay',
  'Plastic',
  'Candy',
  'Paper',
  'Ticket',
  'Festive',
]
export const colors = [
  '#106ba9',
  '#6a1210',
  '#d4d3ea',
  '#9ba963',
  '#009d12',
  '#976527',
  '#3368bd',
  '#ad4538',
  '#b19b44',
  '#b34289',
  '#70787e',
  '#98734a',
  '#ad3839',
]
export const id = (s: string) => s.toLowerCase().replace(/[^a-z]/g, '')
export type Reading = {
  ts: number
  name: string
  value: number
  source: string
}
export type Planter = {
  ts: number
  name: string
  label: string
  action: 'Planted' | 'Growth' | 'Harvested' | 'Reported'
  field: string
  progress: number | null
  harvest: number | null
}
export type Snapshot = { now: number; samples: Reading[]; events: Planter[] }
export const displayName = (p: Planter) =>
  pots.find((n) => id(n) === p.name) ?? p.label
export function potIcon(p: Planter) {
  if (!pots.includes(displayName(p))) return
  return (
    '/effects/' +
    p.name +
    (p.name === 'planterofplenty' ? '' : 'planter') +
    '.png'
  )
}
export const fieldKey = (field: string) =>
  id(field).replace(/(field|patch|forest)$/, '')
export const fieldIcon = (field: string) =>
  fields.flat().some((n) => id(n) === fieldKey(field))
    ? '/fields/' + fieldKey(field) + '.png'
    : undefined

// Only link observations within a single planting. Never extend to the
// current clock, or treat the distance between two reports as growth.
export function history(events: Planter[]) {
  const rows = new Map<string, Planter[][]>()
  for (const e of events) {
    const row = rows.get(e.name) ?? []
    const run = row.at(-1)
    const last = run?.at(-1)
    if (
      !run ||
      !last ||
      last.action === 'Harvested' ||
      e.action === 'Planted' ||
      (last.progress != null &&
        e.progress != null &&
        e.progress < last.progress) ||
      (last.field && e.field && last.field !== e.field)
    ) {
      row.push([e])
    } else run.push(e)
    rows.set(e.name, row)
  }
  // Pack non-overlapping observations like the three tracks in Planter Studio.
  // Keep additional rows when the log has overlapping intervals.
  const lanes: Planter[][][] = [[], [], []]
  const runs = [...rows.values()].flat().sort((a, b) => a[0].ts - b[0].ts)
  for (const run of runs) {
    const lane = lanes.find((l) => (l.at(-1)?.at(-1)?.ts ?? -1) < run[0].ts)
    if (lane) lane.push(run)
    else lanes.push([run])
  }
  return lanes
}

export function nectarIcon(field: string) {
  const i = fields.findIndex((group) =>
    group.some((n) => id(n) === fieldKey(field)),
  )
  return i < 0 ? undefined : '/effects/' + id(names[i]) + '.png'
}
