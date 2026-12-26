'use client'
import { useEffect, useState } from 'react'
import { Modal } from './Feedback'
import type { AccountState } from './model'

type Config = { channel: string; user: string; saved: boolean; status: string }
export default function ReportConnection({
  account,
  close,
}: {
  account: AccountState
  close: () => void
}) {
  const url = '/api/accounts/' + account.id + '/reports'
  const [config, set] = useState<Config | null>(null)
  const [error, fail] = useState(''),
    [busy, wait] = useState(false),
    [confirm, ask] = useState(false)
  const [channel, change] = useState('')
  const [message, say] = useState('')
  async function request(method: string, body?: object, signal?: AbortSignal) {
    const r = await fetch(url, {
      method,
      signal,
      cache: 'no-store',
      headers: {
        'X-Dashboard-Settings': '1',
        'Content-Type': 'application/json',
      },
      body: body ? JSON.stringify(body) : undefined,
    })
    const data = await r.json()
    if (!r.ok)
      throw new Error(
        typeof data.detail === 'string' ? data.detail : 'Connection failed.',
      )
    return data as Config
  }
  useEffect(() => {
    const abort = new AbortController()
    request('GET', undefined, abort.signal)
      .then((data) => {
        set(data)
        change(data.channel)
      })
      .catch((e) => {
        if (!abort.signal.aborted) fail(e.message)
      })
    return () => abort.abort()
  }, [url])
  async function save(form?: HTMLFormElement) {
    wait(true)
    fail('')
    say('')
    try {
      const data = await request(
        form ? 'PUT' : 'DELETE',
        form ? Object.fromEntries(new FormData(form)) : undefined,
      )
      set(data)
      change(data.channel)
      ask(false)
      say(
        form ? 'Channel verified. Sync starts automatically.' : 'Disconnected.',
      )
    } catch (e) {
      fail(e instanceof Error ? e.message : 'Could not save settings.')
    } finally {
      wait(false)
    }
  }
  const keep = config?.saved && channel === config.channel
  return (
    <Modal
      title={'Discord · ' + account.name}
      close={() => {
        if (!busy) close()
      }}
    >
      <form
        className="report-settings"
        autoComplete="off"
        onSubmit={(e) => {
          e.preventDefault()
          if (!busy && config && !confirm) void save(e.currentTarget)
        }}
      >
        {config && !confirm && (
          <fieldset disabled={busy} key={JSON.stringify(config) + message}>
            <p>
              Import Revolution hourly reports for {account.id}. The host
              encrypts your credentials with Windows.
            </p>
            <label>
              Bot token
              <input
                type="password"
                name="token"
                autoComplete="new-password"
                spellCheck={false}
                required={!keep}
                maxLength={256}
                placeholder={
                  keep ? 'Saved · leave blank to keep' : 'Paste bot token'
                }
              />
            </label>
            <label>
              Channel ID
              <input
                name="channel"
                inputMode="numeric"
                required
                pattern="[0-9]{15,22}"
                maxLength={22}
                value={channel}
                onChange={(e) => change(e.target.value.trim())}
                placeholder="Hourly report channel"
              />
            </label>
            <label>
              User ID <span>(optional)</span>
              <input
                name="user"
                inputMode="numeric"
                pattern="[0-9]{15,22}"
                maxLength={22}
                defaultValue={config.user}
                placeholder="Discord ping ID"
              />
            </label>
            <small>
              Read-only connection. The user ID is saved for this profile. No
              pings are sent.
            </small>
          </fieldset>
        )}
        {confirm && (
          <p>
            Disconnect this channel? Existing reports will stay in Dashboard.
          </p>
        )}
        <small role="status">
          {busy
            ? 'Checking settings…'
            : error || message || config?.status || 'Loading…'}
        </small>
        <footer>
          {config?.saved && !confirm && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                ask(true)
                fail('')
                say('')
              }}
            >
              Disconnect
            </button>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={() => (confirm ? ask(false) : close())}
          >
            {confirm ? 'Cancel' : 'Close'}
          </button>
          {config &&
            (confirm ? (
              <button
                key="disconnect"
                type="button"
                className="danger"
                disabled={busy}
                onClick={() => save()}
              >
                Disconnect
              </button>
            ) : (
              <button
                key="save"
                className="bee-save"
                disabled={busy}
                type="submit"
              >
                Test &amp; save
              </button>
            ))}
        </footer>
      </form>
    </Modal>
  )
}
