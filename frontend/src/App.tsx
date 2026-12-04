import { useEffect, useState } from 'react'
import { Activity, Bell, ChartNoAxesColumnIncreasing, CircleAlert, Database, LogOut, Plus, RefreshCw, Search, Server, Wifi, WifiOff } from 'lucide-react'
import { useAuth } from './AuthContext'
import DeviceForm from './DeviceForm'
import { ApiError, getDeviceAnalytics, listDevices, updateDeviceStatus, type Device, type DeviceAnalytics, type DeviceStatus, type DeviceType } from './api'
import './App.css'

type LoadState = 'loading' | 'ready' | 'error'

function App() {
  const { user, signOut } = useAuth()
  const [devices, setDevices] = useState<Device[]>([])
  const [inventory, setInventory] = useState<Device[]>([])
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [state, setState] = useState<LoadState>('loading')
  const [summaryState, setSummaryState] = useState<LoadState>('loading')
  const [analyticsState, setAnalyticsState] = useState<LoadState>('loading')
  const [refresh, setRefresh] = useState(0)
  const [formOpen, setFormOpen] = useState(false)
  const [notice, setNotice] = useState('')
  const [statusError, setStatusError] = useState('')
  const [statusUpdatingId, setStatusUpdatingId] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<DeviceStatus | ''>('')
  const [deviceType, setDeviceType] = useState<DeviceType | ''>('')
  const hasFilters = Boolean(search || status || deviceType)

  async function changeDeviceStatus(device: Device, nextStatus: DeviceStatus) {
    if (nextStatus === device.status) return
    setStatusError('')
    setNotice('')
    setStatusUpdatingId(device.device_id)
    try {
      await updateDeviceStatus(device.device_id, nextStatus)
      setNotice(`${device.name} status changed to ${nextStatus}.`)
      setRefresh((value) => value + 1)
    } catch (error) {
      setStatusError(error instanceof ApiError && error.status === 403
        ? 'Your account cannot change device status.'
        : 'Unable to update device status. Try again.')
    } finally {
      setStatusUpdatingId('')
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    async function loadInventory() {
      setSummaryState('loading')
      try {
        setInventory(await listDevices(new URLSearchParams(), controller.signal))
        setSummaryState('ready')
      } catch {
        if (!controller.signal.aborted) setSummaryState('error')
      }
    }
    void loadInventory()
    return () => controller.abort()
  }, [refresh])

  useEffect(() => {
    const controller = new AbortController()
    async function loadAnalytics() {
      setAnalyticsState('loading')
      try {
        setAnalytics(await getDeviceAnalytics(controller.signal))
        setAnalyticsState('ready')
      } catch {
        if (!controller.signal.aborted) setAnalyticsState('error')
      }
    }
    void loadAnalytics()
    return () => controller.abort()
  }, [refresh])

  useEffect(() => {
    const controller = new AbortController()
    async function loadDevices() {
      setState('loading')
      try {
        const params = new URLSearchParams()
        if (search) params.set('search', search)
        if (status) params.set('status', status)
        if (deviceType) params.set('device_type', deviceType)
        setDevices(await listDevices(params, controller.signal))
        setState('ready')
      } catch {
        if (!controller.signal.aborted) setState('error')
      }
    }
    void loadDevices()
    return () => controller.abort()
  }, [refresh, search, status, deviceType])

  const online = inventory.filter((device) => device.status === 'online').length
  const offline = inventory.filter((device) => device.status === 'offline').length
  const counts = [
    { label: 'Total Devices', value: inventory.length, icon: Database, tone: 'total', caption: 'Registered devices' },
    { label: 'Online Devices', value: online, icon: Wifi, tone: 'online', caption: 'Currently online' },
    { label: 'Offline Devices', value: offline, icon: WifiOff, tone: 'offline', caption: 'Currently offline' },
  ]

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand"><span className="brand-icon"><Activity size={21} /></span><span>NetPulse</span></div>
        <span className="topbar-label">NETWORK OPERATIONS</span>
        <div className="account-menu"><span className="account-identity"><strong>{user?.username}</strong><span>{user?.role}</span></span><button className="logout-button" type="button" onClick={signOut} title="Sign out"><LogOut size={16} /><span>Sign out</span></button></div>
      </header>
      <main className="content">
        <div className="page-heading">
          <div><p className="eyebrow">OVERVIEW <span>/</span> DEVICES</p><h1>Device inventory</h1><p className="subtitle">Your network, at a glance.</p></div>
          <div className="heading-actions"><button className="refresh-button" type="button" onClick={() => setRefresh((value) => value + 1)} disabled={state === 'loading'}><RefreshCw size={16} /> Refresh</button>{user?.role === 'admin' && <button className="primary-button" type="button" onClick={() => { setNotice(''); setFormOpen(true) }}><Plus size={16} /> Add Device</button>}</div>
        </div>

        {notice && <output className="success-message">{notice}</output>}
        {statusError && <p className="status-error" role="alert">{statusError}</p>}

        <section className="metrics" aria-label="Device summary">
          {counts.map(({ label, value, icon: Icon, tone, caption }) => (
            <div className="metric" key={label}>
              <div className="metric-top"><span>{label}</span><span className={`metric-icon ${tone}`}><Icon size={18} /></span></div>
              <strong>{summaryState === 'ready' ? value : '--'}</strong>
              <span className="metric-caption">{caption}</span>
            </div>
          ))}
        </section>
        {summaryState === 'error' && <p className="summary-error" role="alert">Unable to load summary counts. Refresh to try again.</p>}

        <section className="analytics-section" aria-label="Device and alert analytics">
          <div className="analytics-title"><div><p className="eyebrow">INSIGHTS <span>/</span> HEALTH</p><h2>Device analytics</h2></div><span className="analytics-period">LIVE FROM SQLITE</span></div>
          {analyticsState === 'loading' && <output className="analytics-state">Loading analytics...</output>}
          {analyticsState === 'error' && <div className="analytics-state error" role="alert"><CircleAlert size={18} />Unable to load analytics. Refresh to try again.</div>}
          {analyticsState === 'ready' && analytics && (
            <div className="analytics-grid">
              <section className="analytics-panel" aria-labelledby="distribution-heading">
                <div className="panel-heading"><span className="panel-icon distribution-icon"><ChartNoAxesColumnIncreasing size={18} /></span><div><h3 id="distribution-heading">Device distribution</h3><p>{analytics.total_devices} devices grouped by type and status</p></div></div>
                <div className="distribution-list">
                  {analytics.device_type_breakdown.map((item) => {
                    const onlineWidth = item.total_count ? `${item.online_count / item.total_count * 100}%` : '0%'
                    const offlineWidth = item.total_count ? `${item.offline_count / item.total_count * 100}%` : '0%'
                    const label = item.device_type[0].toUpperCase() + item.device_type.slice(1)
                    return (
                      <div className="distribution-row" key={item.device_type}>
                        <div className="distribution-label"><strong>{label}</strong><span>{item.total_count} total</span></div>
                        <div className="stack-track" role="img" aria-label={`${label}: ${item.online_count} online, ${item.offline_count} offline`}>
                          <span className="stack-segment online-segment" style={{ width: onlineWidth }} />
                          <span className="stack-segment offline-segment" style={{ width: offlineWidth }} />
                        </div>
                        <div className="distribution-values"><span><i className="legend-dot online-dot" />Online <b>{item.online_count}</b></span><span><i className="legend-dot offline-dot" />Offline <b>{item.offline_count}</b></span></div>
                      </div>
                    )
                  })}
                </div>
              </section>

              <section className="analytics-panel alert-panel" aria-labelledby="alerts-heading">
                <div className="panel-heading"><span className="panel-icon alert-icon"><Bell size={18} /></span><div><h3 id="alerts-heading">Alert analytics</h3><p>Alert volume and latest device events</p></div></div>
                <div className="alert-metrics">
                  <div><span>Total alerts</span><strong>{analytics.total_alerts}</strong></div>
                  <div><span>Repeated-alert devices</span><strong>{analytics.repeated_alert_devices.length}</strong></div>
                </div>
                <div className="alert-detail-grid">
                  <section className="alert-detail" aria-labelledby="repeat-heading">
                    <h4 id="repeat-heading">Repeated alerts</h4>
                    {analytics.repeated_alert_devices.length ? (
                      <div className="repeat-list">
                        {analytics.repeated_alert_devices.map((item) => <div className="repeat-row" key={item.device_id}><span>{item.device_name}</span><strong>{item.alert_count} alerts</strong></div>)}
                      </div>
                    ) : <p className="analytics-empty">No devices have repeated alerts.</p>}
                  </section>
                  <section className="alert-detail latest-detail" aria-labelledby="latest-heading">
                    <h4 id="latest-heading">Latest alerts</h4>
                    {analytics.latest_alerts.length ? (
                      <div className="latest-list">
                        {analytics.latest_alerts.map((alert) => <article className="latest-alert" key={alert.alert_id}><div><strong>{alert.device_name ?? 'Unknown device'}</strong><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></div><p>{alert.message}</p></article>)}
                      </div>
                    ) : <p className="analytics-empty">No alerts recorded.</p>}
                  </section>
                </div>
              </section>
            </div>
          )}
        </section>

        <section className="inventory" aria-labelledby="inventory-heading">
          <div className="inventory-heading"><div><h2 id="inventory-heading">All devices</h2><p>Network inventory</p></div>{state === 'ready' && <span className="record-count">{devices.length} {devices.length === 1 ? 'device' : 'devices'}</span>}</div>
          <div className="filters" aria-label="Device filters">
            <div className="filter-search"><label htmlFor="search">Search</label><div className="search-field"><Search size={16} aria-hidden="true" /><input id="search" type="search" placeholder="Search device names" value={search} onChange={(event) => setSearch(event.target.value)} /></div></div>
            <div><label htmlFor="status-filter">Status</label><select id="status-filter" value={status} onChange={(event) => setStatus(event.target.value as DeviceStatus | '')}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select></div>
            <div><label htmlFor="type-filter">Device type</label><select id="type-filter" value={deviceType} onChange={(event) => setDeviceType(event.target.value as DeviceType | '')}><option value="">All types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></div>
            <button type="button" className="clear-button" onClick={() => { setSearch(''); setStatus(''); setDeviceType('') }} disabled={!hasFilters}>Clear Filters</button>
          </div>
          {state === 'loading' && <output className="state-message">Loading devices...</output>}
          {state === 'error' && <div className="state-message error" role="alert"><CircleAlert size={20} /><span>Unable to load devices. Check that the API is running, then refresh.</span></div>}
          {state === 'ready' && devices.length === 0 && <div className="state-message"><Server size={22} /><span>{hasFilters ? 'No devices match your filters.' : 'No devices found.'}</span></div>}
          {state === 'ready' && devices.length > 0 && (
            <div className="table-scroll"><table><thead><tr><th scope="col">Device name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th><th scope="col">Device ID</th></tr></thead><tbody>
              {devices.map((device) => <tr key={device.device_id}><td><span className="device-name"><span className="device-icon"><Server size={16} /></span>{device.name}</span></td><td className="type">{device.device_type}</td><td className="mono">{device.ip_address}</td><td>{user?.role === 'admin' ? <select className={`status-select ${device.status}`} aria-label={`Set ${device.name} status`} value={device.status} disabled={statusUpdatingId === device.device_id} onChange={(event) => void changeDeviceStatus(device, event.target.value as DeviceStatus)}><option value="online">Online</option><option value="offline">Offline</option></select> : <span className={`status ${device.status}`}><span aria-hidden="true" />{device.status}</span>}</td><td className="mono device-id">{device.device_id}</td></tr>)}
            </tbody></table></div>
          )}
        </section>
        <footer><span>NETPULSE / DEVICE INVENTORY</span><span>Network operations</span></footer>
      </main>
      {formOpen && user?.role === 'admin' && <DeviceForm onClose={() => setFormOpen(false)} onCreated={(name) => { setFormOpen(false); setNotice(`${name} was added successfully.`); setRefresh((value) => value + 1) }} />}
    </div>
  )
}

export default App