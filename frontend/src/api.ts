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

export type DeviceTypeAnalytics = {
  device_type: DeviceType
  total_count: number
  online_count: number
  offline_count: number
}

export type DeviceAlertCount = {
  device_id: string
  device_name: string
  alert_count: number
}

export type LatestDeviceAlert = {
  alert_id: number
  device_id: string
  device_name: string | null
  message: string
  timestamp: string
}

export type DeviceAnalytics = {
  total_devices: number
  online_count: number
  offline_count: number
  device_type_breakdown: DeviceTypeAnalytics[]
  total_alerts: number
  alert_counts_by_device: DeviceAlertCount[]
  repeated_alert_devices: DeviceAlertCount[]
  latest_alerts: LatestDeviceAlert[]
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

export async function getDeviceAnalytics(signal: AbortSignal): Promise<DeviceAnalytics> {
  const response = await fetch('/analytics/devices', { signal })
  if (!response.ok) throw new Error('Unable to load device analytics')
  return response.json() as Promise<DeviceAnalytics>
}