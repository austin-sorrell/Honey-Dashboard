'use client'
import { useEffect, useState, useRef } from 'react'
import {
  Ban,
  ChevronDown,
  Save,
  Check,
  Circle,
  Minus,
  ExternalLink,
  User,
  Bookmark,
  Plus,
  X,
  Copy as CopyIcon,
  SlidersHorizontal,
  ChevronRight,
  LayoutGrid,
  Radio,
  Search,
} from 'lucide-react'

const host = 'https://groups.beeswarm.live'
const boards = [
  ['Groups', 'puff-run', '/'],
  ['Hangouts', 'chill', '/hangouts'],
  ['Macro Servers', 'macro-server', '/servers'],
  ['Private Servers', 'private-server', '/private'],
] as const
const types = {
  'puff-run': ['Puff Runs', '/puffshrooms', '#ac731f'],
  'sprout-party': ['Sprouts', '/sprout-parties', '#76ce89'],
  'windy-bee': ['Windy Bee', '/windy-bee', '#9ed3f5'],
  stickbug: ['Stick Bug', '/stick-bug', '#cbad88'],
  'retro-swarm': ['Retro Swarm', '/retro-swarm', '#c1a0ff'],
  chill: ['Hangout', '/hangouts', '#e4c475'],
  'macro-server': ['Macro Server', '/servers', '#7fb2ed'],
  'private-server': ['Private Server', '/private', '#abb3c4'],
} as const
type Kind = keyof typeof types
type Group = {
  id: string
  title: string
  type: Kind
  region: string
  players: number
  capacity: number
  full: boolean
  approval: boolean
  active: number
  level: number
  preferred: boolean
  rules: Rule[]
  claimable: boolean
  slots: { field: string; filled: number; capacity: number }[]
}
type Feed = {
  groups: Group[]
  updated: number
  stale: boolean
  partial: boolean
}
const fields = new Set(
  'sunflower dandelion mushroom blue-flower clover strawberry spider bamboo pineapple stump cactus pumpkin pine-tree rose mountain-top pepper coconut'.split(
    ' ',
  ),
)
function age(t: number) {
  const s = Math.max(0, Math.floor(Date.now() / 1000) - t)
  return s < 60
    ? s + 's'
    : s < 3600
      ? Math.floor(s / 60) + 'm'
      : s < 86400
        ? Math.floor(s / 3600) + 'h'
        : Math.floor(s / 86400) + 'd'
}

type Rule = {
  kind: string
  target: string
  minimum: number | null
  preferred: boolean
  choices: string[]
}
type Profile = Record<string, string>
const planters = [
  'Plastic',
  'Blue Clay',
  'Red Clay',
  'Tacky',
  'Pesticide',
  'Heat Treated',
  'Hydroponic',
  'Petal',
  'Planter of Plenty',
  'Festive',
  'Ticket',
]
const numeric = [
  'hive_level',
  'bee_count',
  'hive_slots',
  'gifted_count',
  'digital_bee_drives',
]
const ranks = 'bronze silver gold diamond supreme'
const gear: Record<string, string> = {
  hive_color: 'blue red white mixed',
  mask: 'honey fire bubble demon diamond gummy',
  collector: 'porcelain_dipper petal_wand dark_scythe tide_popper gummyballer',
  sprinkler:
    'basic_sprinkler silver_soakers golden_gushers diamond_drenchers supreme_saturator',
  star_amulet: ranks,
  star_passive:
    'pop_star scorching_star gummy_star star_saw star_shower guiding_star',
  cog_amulet: ranks,
  quest_policy: 'no_quests polar_bear_only no_bug_run quests_allowed',
  mondo: 'off on 60s 120s',
  gather_interrupt: 'on off',
  boosting: 'allowed not_allowed',
  field: [...fields].join(' '),
}
const pretty = (s: string) =>
  s.replace(/[_-]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
const fieldName = (v: string) =>
  (
    ({
      pine: 'pine-tree',
      blueflower: 'blue-flower',
      mountain: 'mountain-top',
      mountaintop: 'mountain-top',
      pinetree: 'pine-tree',
    }) as Record<string, string>
  )[v] || v
const fieldImage = (v: string) =>
  '/finder/' + fieldName(v).replaceAll('-', '') + '.png'
const activity = (v: string, size = 21) => (
  <img src={'/finder/' + v + '.png'} width={size} height={size} alt="" />
)
const prefixes: Record<string, string> = {
  collector: 'tool',
  mask: 'mask',
  sprinkler: 'sprinkler',
  star_amulet: 'star',
  star_passive: 'star',
  cog_amulet: 'cog',
}
function icon(v: string, category = '') {
  if (prefixes[category])
    return activity(
      prefixes[category] + '-' + (v === 'basic_sprinkler' ? 'basic' : v),
      26,
    )
  v = fieldName(v)
  const src = fields.has(v)
    ? fieldImage(v)
    : planters.includes(v)
      ? '/effects/' +
        v.toLowerCase().replaceAll(' ', '') +
        (v === 'Planter of Plenty' ? '' : 'planter') +
        '.png'
      : ''
  return src ? <img src={src} width="27" height="27" alt="" /> : null
}
function ruleText(r: Rule) {
  return [
    pretty(r.target || r.kind),
    r.minimum !== null ? r.minimum + '+' : '',
    r.choices.map(pretty).join(' / '),
    r.preferred ? ' · Preferred' : '',
  ]
    .filter(Boolean)
    .join(' ')
}
function meets(r: Rule, p: Profile) {
  const v = p[r.kind]
  if (!v || r.target) return undefined
  if (r.minimum !== null && numeric.includes(r.kind))
    return Number(v) >= r.minimum
  if (r.choices.length && gear[r.kind])
    return r.choices.some((x) =>
      v.split(',').includes(r.kind === 'field' ? fieldName(x) : x),
    )
}
function match(g: Group, p: Profile) {
  const required = g.rules.filter((r) => !r.preferred).map((r) => meets(r, p))
  return required.includes(false)
    ? 'Unmet'
    : required.includes(undefined)
      ? 'Check profile'
      : required.length
        ? 'Matches'
        : ''
}
function link(g: Group) {
  return host + types[g.type][1] + '?groupId=' + g.id
}

function Panel({
  subtitle,
  title,
  group,
  close,
  children,
  modal = false,
}: {
  title: string
  subtitle?: string
  group?: Group
  close: () => void
  children: React.ReactNode
  modal?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    return () => el.close()
  }, [])
  return (
    <dialog
      ref={ref}
      className={'gf gf-dialog ' + (modal ? 'gf-modal' : '')}
      aria-label={title}
      onCancel={(e) => {
        e.stopPropagation()
        close()
      }}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="gf-inner">
        <header>
          {group ? (
            <div className="gf-details-heading">
              <span
                className="gf-symbol"
                style={{ color: types[group.type][2] }}
              >
                {activity(group.type, 30)}
              </span>
              <div>
                <small>
                  {types[group.type][0]} · {group.region}
                </small>
                <strong style={{ display: 'block' }}>{title}</strong>
              </div>
            </div>
          ) : (
            <div>
              <strong>{title}</strong>
              {subtitle && <p>{subtitle}</p>}
            </div>
          )}
          <button aria-label="Close" onClick={close}>
            <X size={16} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  )
}
function hiveIcon(v: string) {
  return v === 'mixed' ? (
    <span className="gp-mixed" />
  ) : (
    activity(
      'mask-' + (v === 'red' ? 'demon' : v === 'white' ? 'gummy' : 'diamond'),
      24,
    )
  )
}
function Tiles({
  editor = false,
  items,
  value,
  set,
  category = '',
  multi = false,
}: {
  editor?: boolean
  items: string[]
  value: string
  set: (s: string) => void
  category?: string
  multi?: boolean
}) {
  const selected = value.split(',').filter(Boolean)
  return (
    <div className="gf-tiles" data-category={category}>
      {editor && !multi && (
        <button aria-label="None" aria-pressed={!value} onClick={() => set('')}>
          <Ban size={27} />
          {category !== 'hive_color' && 'None'}
        </button>
      )}
      {items.map((v) => (
        <button
          key={v}
          aria-pressed={selected.includes(v)}
          onClick={() =>
            set(
              (selected.includes(v)
                ? selected.filter((x) => x !== v)
                : multi
                  ? [...selected, v]
                  : [v]
              ).join(','),
            )
          }
        >
          {category === 'hive_color' ? hiveIcon(v) : icon(v, category)}
          <span>
            {category === 'mask' ? (
              pretty(v) + ' Mask'
            ) : v === 'gummyballer' ? (
              <>
                Gummy
                <wbr />
                baller
              </>
            ) : v === 'pepper' ? (
              'Pepper Patch'
            ) : /^[0-9]+s$/.test(v) ? (
              v
            ) : (
              pretty(fieldName(v))
            )}
          </span>
        </button>
      ))}
    </div>
  )
}
const bees =
  'baby basic bear bomber brave bubble bucko bumble buoyant carpenter cobalt commander cool crimson demo demon diamond digital exhausted festive fire frosty fuzzy gummy hasty honey lion looker music ninja photon precise puppy rad rage rascal riley shocked shy spicy stubborn tabby tadpole vector vicious windy'.split(
    ' ',
  )
const drives = ['blue', 'red', 'white', 'glitched']
const labels: Record<string, string> = {
  collector: 'Tool',
  star_passive: 'Star passives',
  quest_policy: 'Quests',
  mondo: 'Mondo Chick',
  field: 'Fields',
}
function ProfileSection({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  const [open, toggle] = useState(true)
  return (
    <div className="gp-section">
      <button
        className="gp-heading"
        aria-expanded={open}
        onClick={() => toggle(!open)}
      >
        {title}
        <span>
          {open ? 'Hide' : 'Show'}
          <ChevronDown size={14} />
        </span>
      </button>
      {open && children}
    </div>
  )
}
function ProfileEditor({
  profile,
  save,
  close,
}: {
  profile: Profile
  save: (p: Profile) => void
  close: () => void
}) {
  const [p, set] = useState(profile)
  const [error, report] = useState('')
  const [reading, read] = useState(false)
  const upload = useRef<HTMLInputElement>(null)
  const change = (k: string, v: string) => set((old) => ({ ...old, [k]: v }))
  const selected = (p.bees ?? 'buoyant,tadpole')
    .split(',')
    .filter((b) => bees.includes(b))
  const total = planters.reduce((sum, k) => sum + Number(p[k] || 0), 0)
  function number(k: string, label: string, limit?: number) {
    return (
      <input
        type="number"
        inputMode="numeric"
        aria-label={label}
        min={0}
        max={limit}
        value={p[k] || ''}
        onChange={(e) => {
          const value = e.target.value
          if (value && !e.target.validity.valid) return
          const next = { ...p, [k]: value }
          if (k.startsWith('drive_'))
            next.digital_bee_drives = drives.every((d) => !next['drive_' + d])
              ? ''
              : String(
                  drives.reduce(
                    (n, d) => n + Number(next['drive_' + d] || 0),
                    0,
                  ),
                )
          if (
            k.startsWith('count_') &&
            value &&
            Number(next[k.replace('count_', 'gifted_')]) > Number(value)
          )
            next[k.replace('count_', 'gifted_')] = value
          set(next)
        }}
      />
    )
  }
  function options(k: string) {
    return (
      <div key={k}>
        <h4>
          {labels[k] ||
            pretty(k)
              .replace(' Amulet', ' amulet')
              .replace(' Interrupt', ' interrupt')}
        </h4>
        <Tiles
          category={k}
          items={gear[k].split(' ')}
          value={p[k] || ''}
          set={(v) => change(k, v)}
          multi={k === 'field' || k === 'star_passive'}
          editor
        />
      </div>
    )
  }
  async function photo(file: File) {
    report('')
    if (
      !['image/jpeg', 'image/png', 'image/webp'].includes(file.type) ||
      file.size > 2 * 1024 * 1024
    ) {
      report('Choose a JPEG, PNG or WebP up to 2 MB.')
      return
    }
    read(true)
    try {
      const src = await new Promise<string>((resolve, reject) => {
        const r = new FileReader()
        r.onerror = reject
        r.onload = () => resolve(String(r.result))
        r.readAsDataURL(file)
      })
      const img = new Image()
      img.src = src
      await img.decode()
      change('photo', src)
    } catch {
      report('Could not open this image.')
    } finally {
      read(false)
    }
  }
  return (
    <Panel
      title="Game Profile"
      close={close}
      subtitle="Your profile helps check which groups you qualify for."
    >
      <section className="gf-profile-body">
        <h3>Hive</h3>
        <h4>Hive photo</h4>
        <div className="gp-inline">
          {p.photo ? (
            <img src={p.photo} alt="Hive" className="gp-photo" />
          ) : (
            hiveIcon(p.hive_color || 'blue')
          )}
          <input
            hidden
            type="file"
            ref={upload}
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) void photo(f)
              e.target.value = ''
            }}
          />
          <button disabled={reading} onClick={() => upload.current?.click()}>
            Upload
          </button>
          {p.photo && (
            <button onClick={() => change('photo', '')}>Remove</button>
          )}
        </div>
        {error && <p role="alert">{error}</p>}
        <p>
          JPEG, PNG or WebP up to 2 MB. This profile and photo stay on this
          device.
        </p>
        <a className="gp-board" href={host} target="_blank" rel="noreferrer">
          Manage photo sharing and Discord alerts on the public board{' '}
          <ExternalLink size={14} />
        </a>
        <label>
          Roblox username
          <input
            value={p.username || ''}
            maxLength={20}
            onChange={(e) => change('username', e.target.value)}
          />
        </label>
        <h4>Hive color</h4>
        <Tiles
          category="hive_color"
          editor
          items={['red', 'blue', 'white', 'mixed']}
          value={p.hive_color || ''}
          set={(v) => change('hive_color', v)}
        />
        <div className="gp-four">
          {['hive_level', 'hive_slots', 'bee_count', 'gifted_count'].map(
            (k) => (
              <label key={k}>
                {pretty(k).replace(/ (\w)/, (s) => s.toLowerCase())}
                {number(k, pretty(k))}
              </label>
            ),
          )}
        </div>
        <ProfileSection title="Your Bees">
          {selected.map((b) => (
            <div key={b} className="gp-bee">
              {activity('face-' + b, 30)}
              <strong>{pretty(b)} Bee</strong>
              <label>Count{number('count_' + b, pretty(b) + ' count')}</label>
              <label>
                Gifted
                {number(
                  'gifted_' + b,
                  pretty(b) + ' gifted',
                  p['count_' + b] ? Number(p['count_' + b]) : undefined,
                )}
              </label>
              <button
                aria-label={'Remove ' + pretty(b) + ' Bee'}
                onClick={() => {
                  const next: Profile = {
                    ...p,
                    bees: selected.filter((x) => x !== b).join(','),
                  }
                  delete next['count_' + b]
                  delete next['gifted_' + b]
                  set(next)
                }}
              >
                <X size={15} />
              </button>
            </div>
          ))}
          {selected.length < bees.length && (
            <label className="gp-add">
              <Plus size={15} />
              Add another bee
              <select
                aria-label="Add another bee"
                value=""
                onChange={(e) =>
                  change('bees', [...selected, e.target.value].join(','))
                }
              >
                <option value="" disabled>
                  Choose a bee
                </option>
                {bees
                  .filter((b) => !selected.includes(b))
                  .map((b) => (
                    <option value={b} key={b}>
                      {pretty(b)} Bee
                    </option>
                  ))}
              </select>
            </label>
          )}
        </ProfileSection>
        <ProfileSection title="Equipment">
          <p>Click a selected tile again to clear it.</p>
          {[
            'mask',
            'collector',
            'sprinkler',
            'star_amulet',
            'star_passive',
            'cog_amulet',
          ].map(options)}
        </ProfileSection>
        <ProfileSection title="Planters">
          <p>{total} / 18 total</p>
          <div className="gf-nums gf-planters">
            {planters.map((v) => (
              <div
                key={v}
                className="gf-planter"
                data-active={Number(p[v]) > 0}
              >
                {icon(v)}
                {v === 'Planter of Plenty' ? v : v + ' Planter'}
                <div>
                  <button
                    aria-label={'Remove ' + v}
                    disabled={!Number(p[v])}
                    onClick={() => change(v, String(Number(p[v]) - 1))}
                  >
                    <Minus size={13} />
                  </button>
                  {p[v] || 0}
                  <button
                    aria-label={'Add ' + v}
                    disabled={total >= 18}
                    onClick={() => change(v, String(Number(p[v] || 0) + 1))}
                  >
                    <Plus size={13} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </ProfileSection>
        <ProfileSection title="Digital Bee drives">
          {p.digital_bee_drives && drives.every((d) => !p['drive_' + d]) && (
            <p>
              Saved total of {p.digital_bee_drives} drives. Enter individual
              counts to replace it.
            </p>
          )}
          <div className="gp-four">
            {drives.map((d) => (
              <label className="gp-drive" key={d}>
                {activity('drives-' + d, 30)}
                {pretty(d)} Drive{number('drive_' + d, pretty(d) + ' Drive')}
              </label>
            ))}
          </div>
        </ProfileSection>
        <ProfileSection title="Macro playstyle">
          {[
            'quest_policy',
            'mondo',
            'gather_interrupt',
            'boosting',
            'field',
          ].map(options)}
        </ProfileSection>
        <label className="gp-section">
          Playstyle note
          <input
            value={p.note || ''}
            maxLength={240}
            placeholder="e.g. Prefer macro nights, NA evenings"
            onChange={(e) => change('note', e.target.value)}
          />
        </label>
      </section>
      <footer>
        <button className="gf-blue" disabled={reading} onClick={() => save(p)}>
          <Save size={15} />
          Save profile
        </button>
      </footer>
    </Panel>
  )
}
function Copy({ value, label }: { value: string; label: string }) {
  const [result, set] = useState('')
  return (
    <>
      <button
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(value)
            set('Copied')
          } catch {
            set('Select to copy')
          }
        }}
      >
        {result === 'Copied' ? <Check size={14} /> : <CopyIcon size={14} />}
        {result || label}
      </button>
      {result === 'Select to copy' && (
        <textarea readOnly value={value} onFocus={(e) => e.target.select()} />
      )}
    </>
  )
}
function Application({
  g,
  p,
  close,
}: {
  g: Group
  p: Profile
  close: () => void
}) {
  const slots = g.claimable ? g.slots.filter((s) => s.filled < s.capacity) : []
  const [slot, setSlot] = useState(slots[0]?.field || ''),
    [plant, setPlant] = useState(''),
    [note, setNote] = useState(p.note || '')
  return (
    <Panel
      modal
      title={g.approval ? 'Apply to join' : 'Join group'}
      close={close}
    >
      <section>
        {slots.length > 0 && (
          <>
            <h4>Claim slot</h4>
            <Tiles
              items={slots.map((s) => s.field)}
              value={slot}
              set={setSlot}
            />
          </>
        )}
        {g.type === 'puff-run' && (
          <>
            <h4>Planter (optional)</h4>
            <Tiles items={planters} value={plant} set={setPlant} />
          </>
        )}
        <label>
          Proof note
          <textarea
            placeholder="Stats summary"
            maxLength={400}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </label>
        <p>
          Copy your choices into the board application. Slots are reserved only
          on beeswarm.live.
        </p>
      </section>
      <footer>
        {(slot || plant || note) && (
          <Copy
            key={slot + plant + note}
            value={[pretty(slot), plant, note].filter(Boolean).join(' · ')}
            label="Copy details"
          />
        )}
        <a href={link(g)} target="_blank" rel="noreferrer">
          Continue on board <ExternalLink size={14} />
        </a>
      </footer>
    </Panel>
  )
}
function Details({
  g,
  p,
  saved,
  toggle,
  close,
}: {
  g: Group
  p: Profile
  saved: boolean
  toggle: () => void
  close: () => void
}) {
  const [apply, set] = useState(false)
  return (
    <Panel group={g} title={g.title || types[g.type][0]} close={close}>
      <section>
        <div className="gf-tabs">
          <span>{age(g.active)} ago</span>
          <Copy label="Share" value={link(g)} />
          <button aria-pressed={saved} onClick={toggle}>
            <Bookmark size={15} />
            {saved ? 'Saved' : 'Save'}
          </button>
        </div>
        <article>
          <strong>Requirements</strong>
          {g.rules.map((r, i) => {
            const ok = meets(r, p)
            return (
              <p key={i}>
                <span className="gf-rule-mark">
                  {ok ? (
                    <Check size={17} color="#10c68d" aria-label="Met" />
                  ) : ok === false ? (
                    <X size={16} color="#e5bc78" aria-label="Unmet" />
                  ) : (
                    <Circle size={12} aria-label="Unknown" />
                  )}
                </span>
                {ruleText(r)}{' '}
                {ok !== undefined && ' · Yours ' + pretty(p[r.kind])}
              </p>
            )
          })}
          {!g.rules.length && <p>No public requirements listed.</p>}
        </article>
        {g.slots.length > 0 && (
          <article>
            <strong>{g.claimable ? 'Slots' : 'Field'}</strong>
            <div className="gf-fields">
              {g.slots.map((s, i) => (
                <span key={i}>
                  {icon(s.field)}
                  {pretty(s.field)} {g.claimable && s.filled + '/' + s.capacity}
                </span>
              ))}
            </div>
          </article>
        )}
        <article>
          <strong>Members</strong>
          <p>
            {g.players}
            {g.capacity ? ' / ' + g.capacity : ''} ·{' '}
            {g.full ? 'Full' : g.approval ? 'Approval required' : 'Open'}
          </p>
        </article>
      </section>
      <footer>
        {g.full || g.type.endsWith('server') ? (
          <a href={link(g)} target="_blank" rel="noreferrer">
            Open on board <ExternalLink size={14} />
          </a>
        ) : (
          <button className="gf-blue" onClick={() => set(true)}>
            {g.approval ? 'Apply to join' : 'Join'}
          </button>
        )}
      </footer>
      {apply && <Application g={g} p={p} close={() => set(false)} />}
    </Panel>
  )
}
function Create({ initial, close }: { initial: Kind; close: () => void }) {
  const [kind, setKind] = useState(initial),
    [step, setStep] = useState(0),
    [title, setTitle] = useState(''),
    [note, setNote] = useState(''),
    [region, setRegion] = useState(''),
    [max, setMax] = useState(6),
    [mode, setMode] = useState('Open'),
    [visibility, setVisibility] = useState('Public')
  const [rules, setRules] = useState<Profile>({}),
    [search, setSearch] = useState(''),
    [slots, setSlots] = useState('')
  const server = kind.endsWith('server')
  const steps = [
    ...(!server ? ['Activity'] : []),
    'Details',
    ...(kind !== 'private-server' ? ['Requirements'] : []),
    'Settings',
  ]
  const summary = [
    title,
    types[kind][0],
    note,
    pretty(slots),
    ...Object.entries(rules)
      .filter(([, v]) => v)
      .map(([k, v]) => pretty(k) + ' ' + pretty(v)),
    [region, max + ' players', mode, visibility].join(' · '),
  ]
    .filter(Boolean)
    .join('\n')
  return (
    <Panel
      modal
      title={
        'Create ' +
        (server ? types[kind][0] : 'group') +
        ' · Step ' +
        (step + 1) +
        ' of ' +
        steps.length
      }
      close={close}
    >
      <section key={step}>
        <h3>{steps[step]}</h3>
        {steps[step] === 'Activity' && (
          <div className="gf-tiles">
            {(Object.keys(types) as Kind[]).slice(0, 6).map((k) => {
              const [name] = types[k]
              return (
                <button
                  key={k}
                  aria-pressed={k === kind}
                  onClick={() => setKind(k)}
                >
                  {activity(k, 28)}
                  {name}
                </button>
              )
            })}
          </div>
        )}
        {steps[step] === 'Details' && (
          <>
            <label>
              Title
              <input
                maxLength={120}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </label>
            <label>
              Rules and description
              <textarea
                maxLength={500}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
            </label>
            {kind === 'puff-run' && (
              <>
                <h4>Field slots</h4>
                <Tiles multi items={[...fields]} value={slots} set={setSlots} />
              </>
            )}
          </>
        )}
        {steps[step] === 'Requirements' && (
          <>
            <input
              type="search"
              placeholder="Search requirements"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {[...numeric, ...Object.keys(gear)]
              .filter((k) =>
                pretty(k).toLowerCase().includes(search.toLowerCase()),
              )
              .map((k) => (
                <div key={k}>
                  <h4>{pretty(k)}</h4>
                  {gear[k] ? (
                    <Tiles
                      multi
                      category={k}
                      items={gear[k].split(' ')}
                      value={rules[k] || ''}
                      set={(v) => setRules({ ...rules, [k]: v })}
                    />
                  ) : (
                    <input
                      type="number"
                      min="0"
                      placeholder="Minimum"
                      value={rules[k] || ''}
                      onChange={(e) =>
                        setRules({ ...rules, [k]: e.target.value })
                      }
                    />
                  )}
                </div>
              ))}
          </>
        )}
        {steps[step] === 'Settings' && (
          <>
            <h4>Region</h4>
            <Tiles
              items={['NA', 'EU', 'AS', 'OCE', 'SA']}
              value={region}
              set={setRegion}
            />
            <label>
              Max players
              <input
                type="number"
                min="1"
                max="6"
                value={max}
                onChange={(e) =>
                  setMax(Math.min(6, Math.max(1, +e.target.value)))
                }
              />
            </label>
            <h4>Join mode</h4>
            <Tiles
              items={['Open', 'Approval required']}
              value={mode}
              set={(v) => v && setMode(v)}
            />
            <h4>Visibility</h4>
            <Tiles
              items={['Public', 'Private', 'With password']}
              value={visibility}
              set={(v) => v && setVisibility(v)}
            />
            <p>
              Copy this draft, then use + on the board to finish setup and
              publish. Enter private links only on the board.
            </p>
            <textarea readOnly value={summary} />
          </>
        )}
      </section>
      <footer>
        {step > 0 && <button onClick={() => setStep(step - 1)}>Back</button>}
        {step + 1 < steps.length ? (
          <button
            className="gf-blue"
            disabled={steps[step] === 'Details' && !title.trim()}
            onClick={() => setStep(step + 1)}
          >
            Next
          </button>
        ) : (
          <>
            <Copy key={summary} value={summary} label="Copy draft" />
            <a target="_blank" rel="noreferrer" href={host + types[kind][1]}>
              Open board <ExternalLink size={14} />
            </a>
          </>
        )}
      </footer>
    </Panel>
  )
}
function Listing({
  g,
  open,
  status,
}: {
  g: Group
  open: () => void
  status: string
}) {
  const [name, path, color] = types[g.type]
  const server = g.type.endsWith('server')
  const field = fieldName(g.slots[0]?.field || '')
  const [copied, setCopied] = useState(false)
  const title =
    g.type === 'puff-run'
      ? 'Puff Run'
      : g.type === 'sprout-party'
        ? 'Sprout Party'
        : name
  const subtitle = [
    title,
    age(g.active),
    ...(server ? [pretty(field), ...g.rules.map(ruleText)] : []),
  ]
    .filter(Boolean)
    .join(' · ')
  return (
    <div className="gf-entry">
      <a
        className={'gf-row' + (server ? ' gf-server' : '')}
        onClick={(e) => {
          if (!e.metaKey && !e.ctrlKey && !e.shiftKey) {
            e.preventDefault()
            open()
          }
        }}
        href={host + path + '?groupId=' + g.id}
        target="_blank"
        rel="noopener noreferrer"
      >
        <span className="gf-symbol" style={{ color }}>
          {server && fields.has(field) ? (
            <img width={30} height={30} src={fieldImage(field)} alt="" />
          ) : (
            activity(g.type, 30)
          )}
        </span>
        <div className="gf-info">
          <div>
            <strong>{g.title || name}</strong>
            {g.region && <small>{g.region}</small>}
          </div>
          <span title={subtitle}>{subtitle}</span>
        </div>
        {!server && (
          <>
            <div className="gf-fields">
              {g.slots.map(({ field, filled, capacity }, i) => {
                const label =
                  pretty(field) +
                  (g.claimable ? ' · ' + filled + '/' + capacity : '')
                return fields.has(fieldName(field)) ? (
                  <span
                    key={i}
                    className="gf-stamp"
                    title={label}
                    data-filled={filled > 0}
                  >
                    <img src={fieldImage(field)} alt={label} />
                    {g.claimable && filled > 0 && (
                      <img
                        className="gf-check"
                        src="/finder/check.webp"
                        alt=""
                      />
                    )}
                  </span>
                ) : (
                  <span key={i}>{field}</span>
                )
              })}
            </div>
            <span className="gf-cap">
              {g.capacity <= 8 &&
                Array.from({ length: g.capacity }, (_, i) => (
                  <i key={i} className={i < g.players ? 'taken' : ''} />
                ))}
              <span>
                {g.players}
                {g.capacity > 0 && '/' + g.capacity}
              </span>
            </span>
            <span
              className={
                'gf-status ' +
                (g.full
                  ? 'full'
                  : status === 'Unmet' ||
                      status === 'Check profile' ||
                      (!status && g.approval)
                    ? 'approval'
                    : '')
              }
            >
              {g.full ? 'Full' : status || (g.approval ? 'Approval' : 'Open')}
            </span>
            <ChevronRight size={16} />
          </>
        )}
      </a>
      {server && (
        <div className="gf-actions">
          <a
            href={link(g)}
            target="_blank"
            rel="noreferrer"
            aria-label="Open listing"
            title="Open listing"
          >
            <ExternalLink size={15} />
          </a>
          <button
            title="Copy listing link"
            aria-label="Copy listing link"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(link(g))
                setCopied(true)
                setTimeout(() => setCopied(false), 1500)
              } catch {
                window.prompt('Copy listing link', link(g))
              }
            }}
          >
            {copied ? <Check size={15} /> : <CopyIcon size={15} />}
          </button>
        </div>
      )}
    </div>
  )
}

export default function GroupFinder() {
  const [tab, setTab] = useState(0),
    [kind, setKind] = useState(''),
    [q, setQ] = useState('')
  const [region, setRegion] = useState(''),
    [hideOverride, setHide] = useState<boolean>(),
    [limit, setLimit] = useState(60)
  const [feed, setFeed] = useState<Feed>(),
    [error, setError] = useState(false)
  const [panel, show] = useState(''),
    [saved, setSaved] = useState<string[]>([]),
    [profile, setProfile] = useState<Profile>({})
  const [view, setView] = useState('Browse'),
    [filters, setFilters] = useState(false),
    [looking, setLooking] = useState(false),
    [mode, setMode] = useState(''),
    [storageError, warn] = useState(false)
  useEffect(() => {
    try {
      setSaved(JSON.parse(localStorage.getItem('gf-saved') || '[]'))
      setProfile(JSON.parse(localStorage.getItem('gf-profile') || '{}'))
    } catch {
      warn(true)
    }
  }, [])
  function persist(key: string, data: unknown) {
    try {
      localStorage.setItem('gf-' + key, JSON.stringify(data))
    } catch {
      warn(true)
    }
  }
  const selected = feed?.groups.find((g) => g.id === panel)
  const close = () => show('')
  const board = tab < 2 ? 'run' : tab === 2 ? 'macro-server' : 'private-server'
  useEffect(() => {
    const ctl = new AbortController()
    let busy = false
    async function poll() {
      if (document.hidden || !navigator.onLine || busy) return
      busy = true
      try {
        const r = await fetch('/api/groups?board=' + board, {
          signal: ctl.signal,
          cache: 'no-store',
        })
        if (!r.ok) throw Error()
        const data: Feed = await r.json()
        if (!ctl.signal.aborted) {
          setFeed(data)
          setError(data.stale)
        }
      } catch {
        if (!ctl.signal.aborted) setError(true)
      } finally {
        busy = false
      }
    }
    poll()
    const id = setInterval(poll, board === 'run' ? 15000 : 60000)
    window.addEventListener('online', poll)
    document.addEventListener('visibilitychange', poll)
    return () => {
      ctl.abort()
      clearInterval(id)
      window.removeEventListener('online', poll)
      document.removeEventListener('visibilitychange', poll)
    }
  }, [board])
  // Match the public board without fetching a second copy for the filter.
  const hideByDefault = board === 'run' && view === 'Browse'
  const hide = hideOverride ?? hideByDefault
  const rows = (feed?.groups || []).filter((g) => {
    if (tab === 1) return g.type === 'chill'
    if (tab !== 0) return g.type === board
    return g.type !== 'chill' && (!kind || g.type === kind)
  })
  const list = rows.filter(
    (g) =>
      (view === 'Browse' || saved.includes(g.id)) &&
      (!looking || (!g.full && ['', 'Matches'].includes(match(g, profile)))) &&
      (!mode || g.approval === (mode === 'approval')) &&
      (!hide || !g.full) &&
      (!region || region === g.region) &&
      [
        g.title,
        g.region,
        types[g.type][0],
        ...g.slots.map((s) => s.field.replaceAll('-', ' ')),
      ]
        .join(' ')
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  )
  const reset = () => {
    setKind('')
    setRegion('')
    setQ('')
    setHide(undefined)
    setView('Browse')
    setLooking(false)
    setMode('')
    setFilters(false)
    setLimit(60)
  }
  return (
    <div className="gf gf-board" data-server={tab >= 2}>
      <div className="gf-tabs">
        {boards.map(([name, id], i) => (
          <button
            key={name}
            aria-pressed={tab === i}
            onClick={() => {
              if (tab === i) return
              if (tab >= 2 || i >= 2) {
                setFeed(undefined)
                setError(false)
              }
              reset()
              setTab(i)
            }}
          >
            {activity(id)}
            {name}
          </button>
        ))}
        <button
          className="gf-profile"
          aria-label="Game Profile"
          title="Game Profile"
          onClick={() => show('profile')}
        >
          <User size={16} />
        </button>
        <a
          href={host + boards[tab][2]}
          target="_blank"
          rel="noopener noreferrer"
        >
          <ExternalLink size={15} /> Public board
        </a>
        <button
          aria-label="Create listing"
          title="Create listing"
          className="gf-blue"
          onClick={() => show('create')}
        >
          <Plus size={16} />
        </button>
      </div>
      {storageError && (
        <p>Device storage unavailable. Changes may only last this session.</p>
      )}
      {panel === 'profile' && (
        <ProfileEditor
          profile={profile}
          close={close}
          save={(p) => {
            persist('profile', p)
            setProfile(p)
            close()
          }}
        />
      )}
      {panel === 'create' && (
        <Create
          initial={
            (kind ||
              ['puff-run', 'chill', 'macro-server', 'private-server'][
                tab
              ]) as Kind
          }
          close={close}
        />
      )}
      {selected && (
        <Details
          g={selected}
          close={close}
          p={profile}
          saved={saved.includes(panel)}
          toggle={() => {
            const next = saved.includes(panel)
              ? saved.filter((id) => id !== panel)
              : [...saved, panel]
            setSaved(next)
            persist('saved', next)
          }}
        />
      )}
      {panel && !selected && !['create', 'profile'].includes(panel) && (
        <Panel modal title="Listing expired" close={close}>
          <section>This listing is no longer available.</section>
        </Panel>
      )}
      {!tab && (
        <div className="gf-tabs gf-types">
          <button aria-pressed={!kind} onClick={() => setKind('')}>
            <LayoutGrid size={15} />
            All
          </button>
          {Object.entries(types)
            .slice(0, 5)
            .map(([id, [name]]) => (
              <button
                key={id}
                aria-pressed={kind === id}
                onClick={() => setKind(id)}
              >
                {activity(id)}
                {name}
              </button>
            ))}
        </div>
      )}
      <div className="gf-tools">
        <div className="gf-tabs gf-seg">
          {['Browse', 'Saved'].map((v) => (
            <button
              key={v}
              aria-pressed={view === v}
              onClick={() => setView(v)}
            >
              {v}
            </button>
          ))}
        </div>
        <div className="gf-summary" role="status">
          <span>
            {feed
              ? list.length +
                ' ' +
                (tab < 2 ? 'group' : 'server') +
                (list.length === 1 ? '' : 's') +
                (feed.partial ? ' · Partial list' : '')
              : error
                ? 'Board unavailable'
                : 'Loading groups…'}
          </span>
        </div>
        <label>
          <Search size={16} />
          <input
            type="search"
            placeholder={tab >= 2 ? 'Search servers...' : 'Search...'}
            aria-label="Search groups or fields"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </label>
        {tab < 2 && (
          <button aria-pressed={looking} onClick={() => setLooking(!looking)}>
            <Radio size={15} />
            {looking
              ? 'Cancel search'
              : 'Look for ' + (tab < 2 ? 'groups' : 'servers')}
          </button>
        )}
        <button
          aria-expanded={filters}
          aria-pressed={filters || !!mode || !!region || hide !== hideByDefault}
          onClick={() => setFilters(!filters)}
        >
          <SlidersHorizontal size={15} />
          Filters
        </button>
      </div>
      {looking && (
        <div className="gf-tools gf-watch">
          Watching open spots matching your device profile.{' '}
          <button onClick={() => show('profile')}>Edit profile</button>
        </div>
      )}
      {filters && (
        <div className="gf-tools gf-watch">
          <select
            aria-label="Join mode"
            value={mode}
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="">Any join mode</option>
            <option value="open">Open</option>
            <option value="approval">Approval required</option>
          </select>
          <select
            aria-label="Region"
            value={region}
            onChange={(e) => setRegion(e.target.value)}
          >
            <option value="">All regions</option>
            {Array.from(
              new Set([region, ...(feed?.groups || []).map((g) => g.region)]),
            )
              .filter(Boolean)
              .sort()
              .map((r) => (
                <option key={r}>{r}</option>
              ))}
          </select>
          {tab >= 2 && (
            <button aria-pressed={looking} onClick={() => setLooking(!looking)}>
              Profile matches
            </button>
          )}
          <button aria-pressed={hide} onClick={() => setHide(!hide)}>
            Hide full
          </button>
        </div>
      )}
      {error && feed && <div role="status">Updates paused · Retrying…</div>}
      {!feed &&
        !error &&
        Array.from({ length: 6 }, (_, i) => (
          <div key={i} className="gf-skeleton" />
        ))}
      {list.slice(0, limit).map((g) => (
        <Listing
          key={g.id}
          g={g}
          open={() => show(g.id)}
          status={match(g, profile)}
        />
      ))}
      {list.length > limit && (
        <button onClick={() => setLimit(limit + 60)}>Show more</button>
      )}
      {feed && !list.length && (
        <div className="panel gf-empty">
          {view === 'Saved'
            ? 'No saved listings match this view.'
            : 'No matching listings.'}{' '}
          <button onClick={reset}>Reset filters</button>
        </div>
      )}
    </div>
  )
}
