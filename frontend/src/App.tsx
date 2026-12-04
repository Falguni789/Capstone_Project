import { useEffect, useState } from 'react'
import { Activity, CircleAlert, Database, Plus, RefreshCw, Search, Server, Wifi, WifiOff } from 'lucide-react'
import DeviceForm from './DeviceForm'
import { listDevices, type Device, type DeviceStatus, type DeviceType } from './api'
import './App.css'

type LoadState = 'loading' | 'ready' | 'error'

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [inventory, setInventory] = useState<Device[]>([])
  const [state, setState] = useState<LoadState>('loading')
  const [summaryState, setSummaryState] = useState<LoadState>('loading')
  const [refresh, setRefresh] = useState(0)
  const [formOpen, setFormOpen] = useState(false)
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<DeviceStatus | ''>('')
  const [deviceType, setDeviceType] = useState<DeviceType | ''>('')
  const hasFilters = Boolean(search || status || deviceType)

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
    { label: 'Total Devices', value: inventory.length, icon: Database, tone: 'total' },
    { label: 'Online Devices', value: online, icon: Wifi, tone: 'online' },
    { label: 'Offline Devices', value: offline, icon: WifiOff, tone: 'offline' },
  ]

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand"><span className="brand-icon"><Activity size={21} /></span><span>NetPulse</span></div>
        <span className="topbar-label">NETWORK OPERATIONS</span>
      </header>
      <main className="content">
        <div className="page-heading">
          <div><p className="eyebrow">OVERVIEW <span>/</span> DEVICES</p><h1>Device inventory</h1><p className="subtitle">Your network, at a glance.</p></div>
          <div className="heading-actions"><button className="refresh-button" type="button" onClick={() => setRefresh((value) => value + 1)} disabled={state === 'loading'}><RefreshCw size={16} /> Refresh</button><button className="primary-button" type="button" onClick={() => { setNotice(''); setFormOpen(true) }}><Plus size={16} /> Add Device</button></div>
        </div>

        {notice && <p className="success-message" role="status">{notice}</p>}

        <section className="metrics" aria-label="Device summary">
          {counts.map(({ label, value, icon: Icon, tone }) => (
            <div className="metric" key={label}>
              <div className="metric-top"><span>{label}</span><span className={`metric-icon ${tone}`}><Icon size={18} /></span></div>
              <strong>{summaryState === 'ready' ? value : '--'}</strong>
              <span className="metric-caption">{tone === 'total' ? 'Registered devices' : tone === 'online' ? 'Currently online' : 'Currently offline'}</span>
            </div>
          ))}
        </section>
        {summaryState === 'error' && <p className="summary-error" role="alert">Unable to load summary counts. Refresh to try again.</p>}

        <section className="inventory" aria-labelledby="inventory-heading">
          <div className="inventory-heading"><div><h2 id="inventory-heading">All devices</h2><p>Network inventory</p></div>{state === 'ready' && <span className="record-count">{devices.length} {devices.length === 1 ? 'device' : 'devices'}</span>}</div>
          <div className="filters" aria-label="Device filters">
            <div className="filter-search"><label htmlFor="search">Search</label><div className="search-field"><Search size={16} aria-hidden="true" /><input id="search" type="search" placeholder="Search device names" value={search} onChange={(event) => setSearch(event.target.value)} /></div></div>
            <div><label htmlFor="status-filter">Status</label><select id="status-filter" value={status} onChange={(event) => setStatus(event.target.value as DeviceStatus | '')}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select></div>
            <div><label htmlFor="type-filter">Device type</label><select id="type-filter" value={deviceType} onChange={(event) => setDeviceType(event.target.value as DeviceType | '')}><option value="">All types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></div>
            <button type="button" className="clear-button" onClick={() => { setSearch(''); setStatus(''); setDeviceType('') }} disabled={!hasFilters}>Clear Filters</button>
          </div>
          {state === 'loading' && <div className="state-message" role="status">Loading devices...</div>}
          {state === 'error' && <div className="state-message error" role="alert"><CircleAlert size={20} /><span>Unable to load devices. Check that the API is running, then refresh.</span></div>}
          {state === 'ready' && devices.length === 0 && <div className="state-message"><Server size={22} /><span>{hasFilters ? 'No devices match your filters.' : 'No devices found.'}</span></div>}
          {state === 'ready' && devices.length > 0 && (
            <div className="table-scroll"><table><thead><tr><th scope="col">Device name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th><th scope="col">Device ID</th></tr></thead><tbody>
              {devices.map((device) => <tr key={device.device_id}><td><span className="device-name"><span className="device-icon"><Server size={16} /></span>{device.name}</span></td><td className="type">{device.device_type}</td><td className="mono">{device.ip_address}</td><td><span className={`status ${device.status}`}><span aria-hidden="true" />{device.status}</span></td><td className="mono device-id">{device.device_id}</td></tr>)}
            </tbody></table></div>
          )}
        </section>
        <footer><span>NETPULSE / DEVICE INVENTORY</span><span>Network operations</span></footer>
      </main>
      {formOpen && <DeviceForm onClose={() => setFormOpen(false)} onCreated={(name) => { setFormOpen(false); setNotice(`${name} was added successfully.`); setRefresh((value) => value + 1) }} />}
    </div>
  )
}

export default App