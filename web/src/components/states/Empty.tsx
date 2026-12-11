interface EmptyProps {
  message: string
}

export default function Empty({ message }: EmptyProps) {
  return <p className="border-y border-dotted border-jet/40 py-3 font-display italic">{message}</p>
}
