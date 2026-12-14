import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../services/api'

// Loads data from the API, optionally refreshing every `every` milliseconds.
// `load` must be a stable function (defined outside the component).
export default function useApi(load, every) {
  const [state, setState] = useState({ data: null, error: '' })

  const reload = useCallback(
    () =>
      load()
        .then((data) => setState({ data, error: '' }))
        .catch((e) => setState((s) => ({ ...s, error: errorMessage(e) }))),
    [load],
  )

  useEffect(() => {
    reload()
    if (!every) return undefined
    const id = setInterval(reload, every)
    return () => clearInterval(id)
  }, [reload, every])

  return { ...state, reload }
}
