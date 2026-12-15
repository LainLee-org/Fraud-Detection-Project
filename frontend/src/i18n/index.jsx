import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { ar } from './ar'
import { fr } from './fr'

// Keys are the English text itself, so English needs no dictionary and a missing
// translation simply shows the English. Anything the server sends that is not in a
// dictionary (some error messages) stays in English.
const DICTS = { en: {}, fr, ar }

export const LANGS = [
  { id: 'en', short: 'EN', name: 'English', dir: 'ltr' },
  { id: 'fr', short: 'FR', name: 'Français', dir: 'ltr' },
  { id: 'ar', short: 'ع', name: 'العربية', dir: 'rtl' },
]

// Messages that carry numbers: matched as patterns, the numbers carried into the translation.
const PATTERNS = {
  fr: [
    [/^Amount is ([\d.]+) times what this payer usually spends here\.$/, "Le montant est $1 fois ce que ce payeur dépense habituellement ici."],
    [/^(\d+) payments within 10 minutes\.$/, '$1 paiements en 10 minutes.'],
    [/^(\d+) payments within 10 minutes from a device new to this payer\.$/, "$1 paiements en 10 minutes depuis un appareil nouveau pour ce payeur."],
    [/^(\d+) different payers paid this account within an hour\.$/, '$1 payeurs différents ont payé ce compte en moins d’une heure.'],
    [/^The fraud model scored this payment ([\d.]+)\.$/, 'Le modèle de fraude a attribué le score $1 à ce paiement.'],
    [/^Possible mule account: (\d+) different people sent money to it within an hour\.$/, 'Compte mule possible : $1 personnes différentes lui ont envoyé de l’argent en moins d’une heure.'],
    [/^This shop's registration is (\w+)\.$/, "L'enregistrement de ce commerce est « $1 »."],
    [/^This shop is registered in (.+), but you are in (.+)\.$/, 'Ce commerce est enregistré à $1, mais vous êtes à $2.'],
  ],
  ar: [
    [/^Amount is ([\d.]+) times what this payer usually spends here\.$/, 'المبلغ يعادل $1 مرة ما ينفقه هذا الدافع عادةً هنا.'],
    [/^(\d+) payments within 10 minutes\.$/, '$1 دفعات خلال 10 دقائق.'],
    [/^(\d+) payments within 10 minutes from a device new to this payer\.$/, '$1 دفعات خلال 10 دقائق من جهاز جديد على هذا الدافع.'],
    [/^(\d+) different payers paid this account within an hour\.$/, 'دفع $1 دافعين مختلفين إلى هذا الحساب خلال ساعة.'],
    [/^The fraud model scored this payment ([\d.]+)\.$/, 'منح نموذج الاحتيال هذه الدفعة الدرجة $1.'],
    [/^Possible mule account: (\d+) different people sent money to it within an hour\.$/, 'حساب وسيط محتمل: أرسل إليه $1 أشخاص مختلفين أموالًا خلال ساعة.'],
    [/^This shop's registration is (\w+)\.$/, 'حالة تسجيل هذا المتجر: $1.'],
    [/^This shop is registered in (.+), but you are in (.+)\.$/, 'هذا المتجر مسجَّل في $1 لكنك في $2.'],
  ],
}

const I18nContext = createContext(null)

function initialLang() {
  const saved = localStorage.getItem('lang')
  if (DICTS[saved]) return saved
  const guess = (navigator.language || 'en').slice(0, 2)
  return DICTS[guess] ? guess : 'en'
}

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(initialLang)

  useEffect(() => {
    const { dir } = LANGS.find((l) => l.id === lang)
    document.documentElement.lang = lang
    document.documentElement.dir = dir
    localStorage.setItem('lang', lang)
  }, [lang])

  const t = useCallback(
    (key, vars) => {
      if (key == null || key === '') return key
      let text = DICTS[lang][key]
      if (text === undefined) {
        for (const [pattern, template] of PATTERNS[lang] ?? []) {
          if (pattern.test(key)) {
            text = key.replace(pattern, template)
            break
          }
        }
      }
      text ??= key
      return vars ? text.replace(/\{(\w+)\}/g, (m, name) => (name in vars ? vars[name] : m)) : text
    },
    [lang],
  )

  const value = useMemo(() => ({ lang, setLang, t }), [lang, t])
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useI18n() {
  return useContext(I18nContext)
}
