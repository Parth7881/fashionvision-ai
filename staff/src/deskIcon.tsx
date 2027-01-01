// Local line icons. Accessible names stay on the controls.
const strokes = {
  Overview: "M3 3h7v9H3z M14 3h7v5h-7z M3 16h7v5H3z M14 12h7v9h-7z",
  "Sales & returns": "M4 3h16v18l-4-2-4 2-4-2-4 2z M8 8h8 M8 12h5",
  Catalogue: "M3 4h7l11 11-6 6L3 10z M7 7h.01",
  Receiving: "M3 7l9-4 9 4v10l-9 4-9-4z M3 7l9 4 9-4 M12 11v10 M8 5l9 4",
  Reports: "M3 3v18h18M8 16v-5m5 5V5m5 11V8",
  Team: "M15 21v-2a6 6 0 0 0-12 0v2 M5 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M16 4a3 3 0 0 1 0 6 M17 14q5 1 5 7",
  Devices: "M7 2h10q1 0 1 2v16q0 2-2 2H8q-2 0-2-2V4q0-2 1-2 M11 18h2",
  History: "M3 10a9 9 0 1 1 2 8 M3 5v5h5 M12 7v6l3 2",
  Settings:
    "M3 7h5m4 0h9M3 17h10m4 0h4 M8 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
  Pairing:
    "M10 13a5 5 0 0 1 1-6l3-3a5 5 0 1 1 7 7l-3 3 M14 11a5 5 0 0 1-1 6l-3 3a5 5 0 0 1-7-7l3-3",
  Store:
    "M4 10v11h16V10 M2 8l2-5h16l2 5a3 3 0 0 1-5 2 3 3 0 0 1-5 0 3 3 0 0 1-5 0 3 3 0 0 1-5-2 M9 21v-6h6v6",
  Exit: "M10 4H4v16h6 M9 12h12l-4-4 M21 12l-4 4",
  Switch: "M3 7h17l-4-4 M21 17H4l4 4",
  Scan: "M3 8V4h4 M17 4h4v4 M3 16v4h4 M17 20h4v-4 M7 8v8 M11 8v8 M14 8v8 M17 8v8",
  Search: "M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0 M15 15l6 6",
  Done: "M4 12l5 5L20 6",
  Bag: "M4 7h16l1 14H3z M8 9V6a4 4 0 0 1 8 0v3",
};
export function DeskIcon({ name }: { name: keyof typeof strokes }) {
  return (
    <svg
      aria-hidden="true"
      className="desk-icon"
      viewBox="0 0 24 24"
      width="19"
      height="19"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={strokes[name]} />
    </svg>
  );
}
