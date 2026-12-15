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

const data = (request) => request.then((r) => r.data)

export const getOptions = () => data(api.get('/options'))
export const getPayments = () => data(api.get('/payments'))
export const submitPayment = (payment) => data(api.post('/payments', payment))
export const payPayment = (id, payment) => data(api.post(`/payments/${id}/pay`, payment))
export const reportPayment = (id, report) => data(api.post(`/payments/${id}/report`, report))
export const getReviews = () => data(api.get('/reviews'))
export const recordReview = (id, review) => data(api.post(`/reviews/${id}`, review))
export const getAssistantStatus = () => data(api.get('/assistant'))
export const askAssistant = (id, body) => data(api.post(`/reviews/${id}/assist`, body, { timeout: 40000 }))
export const getCaseReport = (id) => data(api.get(`/payments/${encodeURIComponent(id)}/case-report`))
export const getLog = () => data(api.get('/log'))
export const getSummary = () => data(api.get('/summary'))
export const getEvaluation = () => data(api.get('/evaluation'))
export const getTransferEvaluation = () => data(api.get('/evaluation?method=transfer'))
export const checkRecipient = (transfer) => data(api.post('/transfer/check', transfer))

export const decodeQr = (image, city, payerId) => {
  const form = new FormData()
  form.append('payer_id', payerId)
  form.append('city', city)
  form.append('image', image, image.name || 'photo.png')
  return data(api.post('/qr/decode', form))
}

export default api
