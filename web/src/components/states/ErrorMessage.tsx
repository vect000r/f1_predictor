interface ErrorMessageProps {
  message?: string
}

export default function ErrorMessage({
  message = 'Something went wrong. Please try again.',
}: ErrorMessageProps) {
  return (
    <p role="alert" className="border-y-[3px] border-double border-pennred py-3 text-pennred">
      {message}
    </p>
  )
}
