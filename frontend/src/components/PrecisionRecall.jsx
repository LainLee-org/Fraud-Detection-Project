import {
  CartesianGrid, Line, LineChart, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

import { useI18n } from '../i18n'

const percent = (x) => `${Math.round(x * 100)}%`
const AXIS = { fontSize: 12, fill: 'var(--color-muted)' }

function Point({ active, payload }) {
  const { t } = useI18n()
  if (!active || !payload?.length) return null
  const { recall, precision } = payload[0].payload
  return (
    <div className="rounded-[14px] border border-line bg-white px-3 py-2 text-xs shadow-sm">
      <p>{t('Fraud caught: ')}<b>{percent(recall)}</b></p>
      <p>{t('Flags that were fraud: ')}<b>{percent(precision)}</b></p>
    </div>
  )
}

// Precision-recall curve of the model alone, on the synthetic test period.
export default function PrecisionRecall({ curve }) {
  const { t } = useI18n()
  const marks = [
    ['Review', curve.review, 'left'],
    ['Block', curve.block, 'left'],
  ]
  return (
    <div className="mt-6 border-t border-line pt-4">
      <h3 className="font-semibold">{t('Missed fraud against false alarms')}</h3>
      <p className="mt-1 text-sm text-muted">
        {t('Model alone, without the rules. Catching more fraud (to the right) means more of the flags are honest payments (lower).')}
      </p>
      <div className="mt-3 h-72" role="img" aria-label={t('Precision-recall curve of the model')}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={curve.points} margin={{ top: 8, right: 16, bottom: 24, left: 8 }}>
            <CartesianGrid stroke="var(--color-line)" vertical={false} />
            <XAxis
              dataKey="recall" type="number" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]}
              tickFormatter={percent} tick={AXIS} stroke="var(--color-line)"
              label={{ value: t('Fraud caught (recall)'), position: 'bottom', ...AXIS }}
            />
            <YAxis
              type="number" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]}
              tickFormatter={percent} tick={AXIS} stroke="var(--color-line)" width={72}
              label={{ value: t('Precision'), angle: -90, position: 'insideLeft', ...AXIS }}
            />
            <Tooltip content={<Point />} />
            <Line
              dataKey="precision" stroke="var(--color-accent)" strokeWidth={2}
              dot={false} activeDot={{ r: 5 }} isAnimationActive={false}
            />
            {marks.map(([name, point, position]) => (
              <ReferenceDot
                key={name} x={point.recall} y={point.precision} r={5}
                fill="var(--color-ink)" stroke="white" strokeWidth={2}
                label={{ value: t(name.toLowerCase()), position, fontSize: 12, fill: 'var(--color-ink)' }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <table className="mt-2 text-start text-sm">
        <thead className="text-muted">
          <tr>
            <th className="pe-6 font-medium">{t('Model threshold')}</th>
            <th className="pe-6 font-medium">{t('Fraud caught')}</th>
            <th className="font-medium">{t('Flags that were fraud')}</th>
          </tr>
        </thead>
        <tbody>
          {marks.map(([name, point]) => (
            <tr key={name}>
              <td className="pe-6">{t('{name} or above', { name: t(name.toLowerCase()) })}</td>
              <td className="pe-6">{percent(point.recall)}</td>
              <td>{percent(point.precision)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
