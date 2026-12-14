import axios from 'axios'

// All backend calls go through this client. In dev, Vite proxies /api to Flask.
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  timeout: 15000,
})

// Turn any failure into a readable message for the UI (never log request bodies).
export function errorMessage(err) {
  if (err.response?.data?.message) return err.response.data.message
  if (err.code === 'ECONNABORTED') return 'The server took too long to respond.'
  if (err.request) return 'Cannot reach the Sentinel backend. Is it running on port 5000?'
  return 'Something went wrong.'
}

export const getHealth = () => api.get('/health').then((r) => r.data)

export default api
