import type { ReactNode } from 'react'

interface EditorialTableProps {
  label: string
  children: ReactNode
}

export default function EditorialTable({ label, children }: EditorialTableProps) {
  return (
    <div className="overflow-x-auto">
      <table
        aria-label={label}
        className="w-full border-collapse text-left tabular-nums [&_td]:border-b [&_td]:border-dotted [&_td]:border-jet/40 [&_td]:py-2 [&_td]:pr-4 [&_th]:border-b [&_th]:border-jet [&_th]:py-2 [&_th]:pr-4 [&_th]:text-[11px] [&_th]:font-semibold [&_th]:uppercase [&_th]:tracking-[0.2em]"
      >
        {children}
      </table>
    </div>
  )
}
