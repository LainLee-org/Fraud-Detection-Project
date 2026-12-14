export const dzd = (amount) => `${amount.toLocaleString('en-GB')} DZD`
export const time = (iso) => iso.replace('T', ' ')
export const words = (code) => code.replaceAll('_', ' ').toLowerCase()
export const methodName = (method) => (method === 'transfer' ? 'Account transfer' : 'QR')
