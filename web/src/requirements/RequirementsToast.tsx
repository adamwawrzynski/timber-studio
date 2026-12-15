import "./requirements.css";

export function RequirementsToast({ message }: { message: string | null }) {
  return (
    <div role="status" className={message ? "req-toast" : undefined}>
      {message}
    </div>
  );
}
