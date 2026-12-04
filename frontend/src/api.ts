export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'
export type UserRole = 'admin' | 'viewer'

export type AuthUser = {
  id: number
  username: string
  role: UserRole
  is_active: boolean
  created_at: string
}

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

type TokenResponse = {
  access_token: string
  token_type: 'bearer'
  expires_in: number
}

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
let accessToken: string | null = null

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function setAccessToken(token: string | null): void {
  accessToken = token
}

async function request(
  path: string,
  init: RequestInit = {},
  attachToken = true,
): Promise<Response> {
  const url = apiBaseUrl ? new URL(path, `${apiBaseUrl}/`) : path
  const targetOrigin = new URL(url, window.location.origin).origin
  const configuredOrigin = apiBaseUrl ? new URL(apiBaseUrl).origin : window.location.origin
  const headers = new Headers(init.headers)
  if (attachToken && accessToken && targetOrigin === configuredOrigin) {
    headers.set('Authorization', `Bearer ${accessToken}`)
  }

  const response = await fetch(url, {
    ...init,
    headers,
    credentials: 'omit',
    redirect: 'error',
  })
  if (response.status === 401 && attachToken) {
    window.dispatchEvent(new Event('netpulse:unauthorized'))
  }
  return response
}

async function responseError(response: Response, fallback: string): Promise<ApiError> {
  const body: { detail?: string | { msg?: string }[] } = await response.json().catch(() => ({}))
  const detail = typeof body.detail === 'string'
    ? body.detail
    : body.detail?.map((error) => error.msg).filter(Boolean).join('. ')
  return new ApiError(detail || `${fallback} (${response.status}).`, response.status)
}

export async function login(username: string, password: string): Promise<TokenResponse> {
  const response = await request('/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  }, false)
  if (!response.ok) throw await responseError(response, 'Unable to sign in')
  return response.json() as Promise<TokenResponse>
}

export async function getCurrentUser(): Promise<AuthUser> {
  const response = await request('/auth/me')
  if (!response.ok) throw await responseError(response, 'Unable to load your profile')
  return response.json() as Promise<AuthUser>
}

export async function listDevices(params: URLSearchParams, signal: AbortSignal): Promise<Device[]> {
  const query = params.toString()
  const endpoint = query ? `/devices?${query}` : '/devices'
  const response = await request(endpoint, { signal })
  if (!response.ok) throw await responseError(response, 'Unable to load devices')
  return response.json() as Promise<Device[]>
}

export async function registerDevice(device: DeviceCreate): Promise<Device> {
  const response = await request('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (!response.ok) throw await responseError(response, 'Registration failed')
  return response.json() as Promise<Device>
}

export async function updateDeviceStatus(
  deviceId: string,
  status: DeviceStatus,
): Promise<Device> {
  const response = await request(`/devices/${deviceId}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!response.ok) throw await responseError(response, 'Unable to update device status')
  return response.json() as Promise<Device>
}

export async function getDeviceAnalytics(signal: AbortSignal): Promise<DeviceAnalytics> {
  const response = await request('/analytics/devices', { signal })
  if (!response.ok) throw await responseError(response, 'Unable to load device analytics')
  return response.json() as Promise<DeviceAnalytics>
}