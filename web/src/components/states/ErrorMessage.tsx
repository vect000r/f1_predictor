interface ErrorMessageProps {
  message?: string
}

export default function ErrorMessage({
  message = 'Something went wrong. Please try again.',
}: ErrorMessageProps) {
  return (
    <p role="alert" className="border border-jasper p-3 text-jasper">
      {message}
    </p>
  )
}
