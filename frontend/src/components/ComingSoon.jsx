import PageHeader from './PageHeader'

// Phase 1 placeholder: each page is built for real in Phase 6 and wired to its API.
export default function ComingSoon({ title, subtitle, phase }) {
  return (
    <>
      <PageHeader title={title} subtitle={subtitle} />
      <div className="rounded-[22px] border border-dashed border-line bg-white p-8 text-sm text-muted">
        This page is not built yet. It is scheduled for {phase}.
      </div>
    </>
  )
}
