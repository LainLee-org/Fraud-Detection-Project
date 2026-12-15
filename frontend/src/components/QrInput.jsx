import { useEffect, useRef, useState } from 'react'
import { decodeQr, errorMessage } from '../services/api'
import { useI18n } from '../i18n'

const BUTTON = 'rounded-full border border-line bg-white px-3 py-2 text-sm hover:bg-surface disabled:opacity-50'

// Fills the payment form from a QR code: either an image file or a camera picture.
export default function QrInput({ city, payerId, onRead }) {
  const { t } = useI18n()
  const [camera, setCamera] = useState(false)
  const [ready, setReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState({ text: '', bad: false })
  const video = useRef(null)
  const fileInput = useRef(null)

  // The camera runs only while the preview is open.
  useEffect(() => {
    if (!camera) return undefined
    let stream
    let closed = false
    Promise.resolve()
      .then(() => navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } }))
      .then((s) => {
        if (closed) return s.getTracks().forEach((t) => t.stop())
        stream = s
        video.current.srcObject = s
        return undefined
      })
      .catch(() => {
        if (closed) return
        setCamera(false)
        setMessage({ text: 'The camera is not available. Allow access, or upload an image.', bad: true })
      })
    return () => {
      closed = true
      stream?.getTracks().forEach((t) => t.stop())
      setReady(false)
    }
  }, [camera])

  async function read(image) {
    setBusy(true)
    setMessage({ text: 'Reading…', bad: false })
    try {
      onRead(await decodeQr(image, city, payerId), { city, payer_id: payerId })
      setCamera(false)
      setMessage({ text: 'QR code read.', bad: false })
    } catch (e) {
      setMessage({ text: errorMessage(e), bad: true })
    } finally {
      setBusy(false)
    }
  }

  function takePicture() {
    const canvas = document.createElement('canvas')
    canvas.width = video.current.videoWidth
    canvas.height = video.current.videoHeight
    canvas.getContext('2d').drawImage(video.current, 0, 0)
    canvas.toBlob((blob) => read(blob), 'image/png')
  }

  return (
    <div className="mb-4 border-b border-line pb-4">
      <div className="flex flex-wrap gap-2">
        <button type="button" className={BUTTON} disabled={busy} onClick={() => fileInput.current.click()}>
          {t('Upload QR image')}
        </button>
        <button
          type="button"
          className={BUTTON}
          disabled={busy}
          onClick={() => {
            setMessage({ text: '', bad: false })
            setCamera((open) => !open)
          }}
        >
          {camera ? t('Close camera') : t('Use camera')}
        </button>
        <input
          ref={fileInput}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/bmp"
          className="hidden"
          aria-label={t('QR image file')}
          onChange={(e) => {
            const file = e.target.files[0]
            e.target.value = '' // so the same file can be chosen again
            if (file) read(file)
          }}
        />
      </div>
      {camera && (
        <div className="mt-3">
          <video
            ref={video}
            autoPlay
            playsInline
            muted
            onLoadedData={() => setReady(true)}
            className="w-full max-w-sm rounded-[18px] bg-navy-950"
          />
          <button
            type="button"
            className="mt-2 rounded-full bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            disabled={!ready || busy}
            onClick={takePicture}
          >
            {t('Take picture')}
          </button>
        </div>
      )}
      {message.text && (
        <p role="status" className={`mt-2 text-sm ${message.bad ? 'text-danger' : 'text-muted'}`}>
          {t(message.text)}
        </p>
      )}
    </div>
  )
}
