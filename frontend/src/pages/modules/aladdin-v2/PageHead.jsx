export default function PageHead({
  title,
  division,
  plant,
  period,
  source,
  children,
}) {
  return (
    <header className="cd-page-head">
      <div>
        <p className="cd-page-eyebrow">Aladdin V2 · Loss & cost optimizer</p>
        <h1>{title}</h1>
        <p className="cd-page-meta">
          {[division, plant, period].filter(Boolean).join(" · ")}
          {source ? ` · ${source}` : ""}
        </p>
      </div>
      {children ? <div className="cd-page-controls">{children}</div> : null}
    </header>
  );
}
