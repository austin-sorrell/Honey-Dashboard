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
]
export const colors = [
  '#106ba9',
  '#651915',
  '#d4d3ea',
  '#9ba963',
  '#008a26',
  '#976527',
  '#3368bd',
  '#ad4538',
  '#b19b44',
  '#b34289',
  '#70787e',
  '#98734a',
]
export const id = (s: string) => s.toLowerCase().replace(/[^a-z]/g, '')
export type Track = {
  row: number
  pot: number
  field: string
  start: number
  end: number
  gain: number
  reported?: boolean
}
export type Snapshot = {
  at: number
  now: number
  levels: Record<string, number>
  active: {
    name: string
    field: string
    progress?: number
    ts?: number
    harvest?: number
  }[]
  projected: Record<string, number>
}
export const nectar = (field: string) =>
  fields.findIndex((group) => group.includes(field))
// Nominal hours at 100% growth. Field speed estimates assume no degradation.
const hours = [12, 12, 14, 8, 10, 16, 6, 6, 2, 4, 1, 2]
const bonuses = [
  [1.4, 1, 1, 1.4, 1],
  [1, 1.4, 1, 1, 1.4],
  [1.5, 1, 1.5, 1, 1],
  [1.25, 1, 1.25, 1, 1],
  [1, 1.3, 1.3, 1, 1],
  [1.5, 1.5, 1.5, 1.5, 1.5],
  [1.2, 1, 1, 1.2, 1],
  [1, 1, 1.2, 1, 1.2],
  [1, 1, 1, 1, 1],
  [1, 1.2, 1, 1, 1],
  [0.75, 0.75, 0.75, 0.75, 0.75],
  [2, 2, 2, 2, 2],
]
const speed: Record<string, number>[] = [
  {
    bamboo: 1.375,
    blueflower: 1.345,
    cactus: 1.25,
    clover: 1.17,
    coconut: 1.023,
    dandelion: 1.0485,
    mountaintop: 1.25,
    pinetree: 1.42,
    pineapple: 1.025,
    pumpkin: 1.105,
    stump: 1.375,
    sunflower: 1.075,
  },
  {
    cactus: 1.215,
    clover: 1.17,
    coconut: 1.03,
    dandelion: 1.028,
    mountaintop: 1.25,
    mushroom: 1.3425,
    pepper: 1.46,
    pineapple: 1.03,
    pumpkin: 1.11,
    rose: 1.41,
    strawberry: 1.345,
    stump: 1.03,
    sunflower: 1.0835,
  },
  {
    bamboo: 1.125,
    blueflower: 1.155,
    cactus: 1.035,
    clover: 1.16,
    coconut: 1.447,
    dandelion: 1.4235,
    mushroom: 1.1575,
    pepper: 1.04,
    pinetree: 1.08,
    pineapple: 1.445,
    pumpkin: 1.285,
    rose: 1.09,
    spider: 1.5,
    strawberry: 1.155,
    stump: 1.095,
    sunflower: 1.3415,
  },
  {
    blueflower: 1.5,
    clover: 1.5,
    dandelion: 1.5,
    mushroom: 1.5,
    sunflower: 1.5,
  },
  { bamboo: 1.6, spider: 1.6, strawberry: 1.6 },
  { coconut: 1.5, mountaintop: 1.5, pepper: 1.5, stump: 1.5 },
  {
    bamboo: 1.1875,
    blueflower: 1.1725,
    cactus: 1.125,
    clover: 1.085,
    coconut: 1.0115,
    dandelion: 1.02425,
    mountaintop: 1.125,
    pinetree: 1.21,
    pineapple: 1.0125,
    pumpkin: 1.0525,
    stump: 1.1875,
    sunflower: 1.0375,
  },
  {
    cactus: 1.1075,
    clover: 1.085,
    coconut: 1.015,
    dandelion: 1.014,
    mountaintop: 1.125,
    mushroom: 1.17125,
    pepper: 1.23,
    pineapple: 1.015,
    pumpkin: 1.055,
    rose: 1.205,
    strawberry: 1.1725,
    stump: 1.015,
    sunflower: 1.04175,
  },
  {},
  { coconut: 1.5, pineapple: 1.5, strawberry: 1.5 },
  {},
  {},
]
export function track(
  row: number,
  pot: number,
  field: string,
  start: number,
): Track {
  return {
    row,
    pot,
    field,
    start,
    end: start + Math.round((hours[pot] * 60) / (speed[pot][id(field)] || 1)),
    gain: Math.round(hours[pot] * 60 * bonuses[pot][nectar(field)]),
  }
}
export function conflict(a: Track, b: Track) {
  return (
    a.start < b.end &&
    b.start < a.end &&
    (a.row === b.row || a.pot === b.pot || a.field === b.field)
  )
}
export function recorded(s: Snapshot) {
  const result: Track[] = []
  for (const p of s.active) {
    const pot = pots.findIndex((x) => id(x) === p.name)
    const field = fields
      .flat()
      .find((f) => id(f) === id(p.field).replace(/(field|patch|forest)$/, ''))
    if (!field || pot < 0) continue
    const t = track(result.length, pot, field, 0)
    const remaining = p.harvest
      ? (p.harvest - (s.at || s.now)) / 60
      : t.end * (1 - (p.progress || 0) / 100) -
        ((s.at || s.now) - (p.ts || s.now)) / 60
    t.end = Math.max(1, Math.round(remaining))
    t.reported = true
    if (t.end <= 2880 && !result.some((x) => conflict(t, x))) result.push(t)
  }
  for (const t of result) {
    const n = nectar(t.field),
      gain = s.projected[names[n]]
    if (gain > 0 && result.filter((x) => nectar(x.field) === n).length === 1)
      t.gain = Math.round(gain * 14.4)
  }
  return result
}
// Nectar accrues at harvest, decays one minute per active minute and caps at 24h.
export function forecast(start: number[], plan: Track[], at: number) {
  const levels = start.slice()
  let last = 0
  for (const t of [...plan].sort((a, b) => a.end - b.end)) {
    if (t.end > at) break
    for (let i = 0; i < 5; i++)
      levels[i] = Math.max(0, levels[i] - (t.end - last))
    const n = nectar(t.field)
    levels[n] = Math.min(1440, levels[n] + t.gain)
    last = t.end
  }
  return levels.map((v) => Math.max(0, v - (at - last)))
}
export function schedule(start: number[], seed: Track[], enabled: number[]) {
  const plan = seed.slice()
  const next = [0, 1, 2].map((r) =>
    Math.max(0, ...seed.filter((t) => t.row === r).map((t) => t.end)),
  )
  while (Math.min(...next) < 2880) {
    const time = Math.min(...next),
      row = next.indexOf(time)
    const choices = enabled
      .flatMap((pot) => fields.flat().map((f) => track(row, pot, f, time)))
      .filter((t) => !plan.some((x) => conflict(t, x)))
    if (!choices.length) {
      next[row] = Math.min(
        2880,
        ...plan.filter((t) => t.end > time).map((t) => t.end),
      )
      continue
    }
    const levels = forecast(start, plan, time)
    const score = (t: Track) => {
      const n = nectar(t.field)
      const target =
        levels[n] +
        plan
          .filter((x) => x.end > time && nectar(x.field) === n)
          .reduce((sum, x) => sum + x.gain, 0)
      const minutes = t.end - time
      const useful = Math.min(t.gain, 1440 - Math.max(0, target - minutes))
      return (
        useful / minutes -
        target / 620 -
        plan.filter((x) => x.field === t.field && time - x.end < 720).length *
          0.32
      )
    }
    const best = choices.reduce((a, b) => (score(a) >= score(b) ? a : b))
    plan.push(best)
    next[row] = best.end
  }
  return plan
}
