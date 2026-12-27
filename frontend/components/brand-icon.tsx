const paths = {
  chat: "M4 5h16v11H9l-5 4zM8 9h8M8 12h5",
  bowl: "M3 11h18a9 8 0 0 1-18 0Zm5-3V5m4 3V3m4 5V5",
  scissors: "M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 12a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM8 8l12 10M8 16 20 6",
  paw: "M12 12c-3 0-6 4-5 7 1 2 3 1 5 1s4 1 5-1c1-3-2-7-5-7ZM5 8v2m4-6v2m6-2v2m4 2v2",
  pulse: "M3 12h4l2-6 5 12 2-6h5",
  plus: "M9 3h6v6h6v6h-6v6H9v-6H3V9h6z",
  bag: "M4 9h16l-1 11H5L4 9Zm4 0V7a4 4 0 0 1 8 0v2",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm5-2 4 4",
  pin: "M12 21s7-5.2 7-11a7 7 0 1 0-14 0c0 5.8 7 11 7 11Zm-3-11 2 2 4-4",
  home: "M3 11 12 3l9 8v10h-6v-6H9v6H3z",
  grid: "M4 4h6v6H4zm10 0h6v6h-6zM4 14h6v6H4zm10 0h6v6h-6z",
  user: "M20 21a8 8 0 0 0-16 0m8-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8",
} as const;

export type BrandIconName = keyof typeof paths;

export function BrandIcon({ name, className = "h-5 w-5" }: { name: BrandIconName; className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}
