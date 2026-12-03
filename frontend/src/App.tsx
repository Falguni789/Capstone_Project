import { useEffect, useState } from 'react'
import { Activity, CircleAlert, Database, RefreshCw, Server, Wifi, WifiOff } from 'lucide-react'
import './App.css'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

type LoadState = 'loading' | 'ready' | 'error'

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [state, setState] = useState<LoadState>('loading')
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    async function loadDevices() {
      setState('loading')
      try {
        const response = await fetch('/devices', { signal: controller.signal })
        if (!response.ok) throw new Error('Unable to load devices')
        const data: Device[] = await response.json()
        setDevices(data)
        setState('ready')
      } catch {
        if (!controller.signal.aborted) setState('error')
      }
    }
    void loadDevices()
    return () => controller.abort()
  }, [refresh])

  const online = devices.filter((device) => device.status === 'online').length
  const offline = devices.filter((device) => device.status === 'offline').length
  const counts = [
    { label: 'Total Devices', value: devices.length, icon: Database, tone: 'total' },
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
          <button className="refresh-button" type="button" onClick={() => setRefresh((value) => value + 1)} disabled={state === 'loading'}><RefreshCw size={16} /> Refresh</button>
        </div>

        <section className="metrics" aria-label="Device summary">
          {counts.map(({ label, value, icon: Icon, tone }) => (
            <div className="metric" key={label}>
              <div className="metric-top"><span>{label}</span><span className={`metric-icon ${tone}`}><Icon size={18} /></span></div>
              <strong>{state === 'ready' ? value : '--'}</strong>
              <span className="metric-caption">{tone === 'total' ? 'Registered devices' : tone === 'online' ? 'Currently online' : 'Currently offline'}</span>
            </div>
          ))}
        </section>

        <section className="inventory" aria-labelledby="inventory-heading">
          <div className="inventory-heading"><div><h2 id="inventory-heading">All devices</h2><p>Network inventory</p></div>{state === 'ready' && <span className="record-count">{devices.length} {devices.length === 1 ? 'device' : 'devices'}</span>}</div>
          {state === 'loading' && <div className="state-message" role="status">Loading devices...</div>}
          {state === 'error' && <div className="state-message error" role="alert"><CircleAlert size={20} /><span>Unable to load devices. Check that the API is running, then refresh.</span></div>}
          {state === 'ready' && devices.length === 0 && <div className="state-message"><Server size={22} /><span>No devices found.</span></div>}
          {state === 'ready' && devices.length > 0 && (
            <div className="table-scroll"><table><thead><tr><th scope="col">Device name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th><th scope="col">Device ID</th></tr></thead><tbody>
              {devices.map((device) => <tr key={device.device_id}><td><span className="device-name"><span className="device-icon"><Server size={16} /></span>{device.name}</span></td><td className="type">{device.device_type}</td><td className="mono">{device.ip_address}</td><td><span className={`status ${device.status}`}><span aria-hidden="true" />{device.status}</span></td><td className="mono device-id">{device.device_id}</td></tr>)}
            </tbody></table></div>
          )}
        </section>
        <footer><span>NETPULSE / DEVICE INVENTORY</span><span>Network operations</span></footer>
      </main>
    </div>
  )
}

export default App