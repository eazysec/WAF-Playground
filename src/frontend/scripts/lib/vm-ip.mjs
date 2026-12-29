// src/frontend/scripts/lib/vm-ip.mjs — Validation de VM_IP (Node.js)
// Usage : import { getVmIp } from './lib/vm-ip.mjs'

const IPV4_RE = /^(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)(\.(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)){3}$/
const NET_PREFIX = '192.168.56.'

export function getVmIp() {
  const ip = process.env.VM_IP
  if (!ip) throw new Error('VM_IP non défini — sourcer exploitation/config.env')
  if (!IPV4_RE.test(ip)) throw new Error(`VM_IP invalide (IPv4 attendu) : '${ip}'`)
  if (!ip.startsWith(NET_PREFIX)) throw new Error(`VM_IP hors réseau host-only : '${ip}'`)
  return ip
}
