import { Activity } from "lucide-react";

export default function EmptyState({ title, text }) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Activity size={20} />
      </div>
      <b>{title}</b>
      <p>{text}</p>
    </div>
  );
}
