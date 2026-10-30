export default function MetricCard({ label, value, description, Icon, color }) {
  return (
    <div className="metric card">
      <div className={`metric-icon ${color}`}>
        <Icon size={19} />
      </div>
      <div className="metric-label">{label}</div>
      <strong>{value}</strong>
      <small>{description}</small>
    </div>
  );
}
