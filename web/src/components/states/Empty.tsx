interface EmptyProps {
  message: string
}

export default function Empty({ message }: EmptyProps) {
  return <p className="p-3 text-jet/70">{message}</p>
}
