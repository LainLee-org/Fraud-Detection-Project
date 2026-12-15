// The currency sign follows the page language; the digits stay Western.
export const dzd = (amount) =>
  `${amount.toLocaleString('en-GB')} ${document.documentElement.lang === 'ar' ? 'دج' : 'DZD'}`
export const time = (iso) => iso.replace('T', ' ')
export const words = (code) => code.replaceAll('_', ' ').toLowerCase()
export const methodName = (method) => (method === 'transfer' ? 'Account transfer' : 'QR')
