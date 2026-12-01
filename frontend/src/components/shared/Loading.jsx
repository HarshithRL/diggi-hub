export default function Loading({ lines = [220, 320, 420], minHeight = "40vh" }) {
  return (
    <div
      className="chat-shell no-rail no-context"
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        minHeight,
        gap: 10,
      }}
    >
      {lines.map((width) => (
        <div key={width} className="skeleton" style={{ width, height: width === lines[0] ? 20 : 14 }} />
      ))}
    </div>
  );
}
