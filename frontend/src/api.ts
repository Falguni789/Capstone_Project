export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export type DeviceCreate = {
  name: string
  device_type: DeviceType
  ip_address: string
}

export async function listDevices(params: URLSearchParams, signal: AbortSignal): Promise<Device[]> {
  const query = params.toString()
  const response = await fetch(`/devices${query ? `?${query}` : ''}`, { signal })
  if (!response.ok) throw new Error('Unable to load devices')
  return response.json() as Promise<Device[]>
}

export async function registerDevice(device: DeviceCreate): Promise<Device> {
  const response = await fetch('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (!response.ok) {
    const body: { detail?: string | { msg?: string }[] } = await response.json().catch(() => ({}))
    const detail = typeof body.detail === 'string'
      ? body.detail
      : body.detail?.map((error) => error.msg).filter(Boolean).join('. ')
    throw new Error(detail || `Registration failed (${response.status}).`)
  }
  return response.json() as Promise<Device>
}