import { useEffect, useRef, useState, type FormEvent } from 'react'
import { X } from 'lucide-react'
import { registerDevice, type DeviceType } from './api'

type Props = {
  onClose: () => void
  onCreated: (name: string) => void
}

function validIPv4(address: string): boolean {
  const parts = address.split('.')
  return parts.length === 4 && parts.every((part) => /^(0|[1-9]\d{0,2})$/.test(part) && Number(part) <= 255)
}

export default function DeviceForm({ onClose, onCreated }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const name = String(data.get('name') ?? '').trim()
    const ipAddress = String(data.get('ip_address') ?? '').trim()
    if (!name) {
      setError('Enter a device name.')
      return
    }
    if (!validIPv4(ipAddress)) {
      setError('Enter a valid IPv4 address.')
      return
    }
    setError('')
    setSubmitting(true)
    try {
      await registerDevice({ name, device_type: data.get('device_type') as DeviceType, ip_address: ipAddress })
      onCreated(name)
    } catch (reason) {
      setError(reason instanceof TypeError ? 'Unable to reach the API. Please try again.' : reason instanceof Error ? reason.message : 'Unable to register device.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <dialog ref={dialog} className="device-dialog" aria-labelledby="form-title" onCancel={(event) => { event.preventDefault(); if (!submitting) onClose() }}>
      <div className="dialog-heading"><div><h2 id="form-title">Add device</h2><p>Register a device in your network.</p></div><button className="icon-button" type="button" title="Close" aria-label="Close" onClick={onClose} disabled={submitting}><X size={19} /></button></div>
      <form onSubmit={submit}>
        <label htmlFor="device-name">Device name</label>
        <input id="device-name" name="name" type="text" maxLength={100} required autoFocus placeholder="e.g. Chennai-Edge-Router" />
        <label htmlFor="device-type">Device type</label>
        <select id="device-type" name="device_type" required defaultValue="">
          <option value="" disabled>Select a type</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option>
        </select>
        <label htmlFor="device-ip">IP address</label>
        <input id="device-ip" name="ip_address" type="text" required inputMode="decimal" placeholder="e.g. 192.168.80.10" />
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="form-actions"><button className="refresh-button" type="button" onClick={onClose} disabled={submitting}>Cancel</button><button className="primary-button" type="submit" disabled={submitting}>{submitting ? 'Adding...' : 'Add device'}</button></div>
      </form>
    </dialog>
  )
}