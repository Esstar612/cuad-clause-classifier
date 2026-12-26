import type { ReactElement } from "react";

const svg = (size: number, width: number, children: ReactElement | ReactElement[], stroke = "currentColor") => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={stroke} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);

const ICONS = {
  logo: svg(16, 2.2, [<path key="a" d="M8 4H5v16h3" />, <path key="b" d="M16 4h3v16h-3" />, <path key="c" d="M9.5 9h5M9.5 12h5M9.5 15h3" />], "#fff"),
  info: svg(14, 2, [<circle key="a" cx="12" cy="12" r="9" />, <path key="b" d="M12 11v5" />, <path key="c" d="M12 8h.01" />]),
  file: svg(15, 1.8, [<path key="a" d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z" />, <path key="b" d="M14 3v5h5" />]),
  upload: svg(22, 1.8, [<path key="a" d="M12 15V3" />, <path key="b" d="m7 8 5-5 5 5" />, <path key="c" d="M5 21h14" />]),
  rerun: svg(14, 2, [<path key="a" d="M21 12a9 9 0 1 1-3-6.7L21 8" />, <path key="b" d="M21 3v5h-5" />]),
  compare: svg(14, 2, [<rect key="a" x="3" y="4" width="18" height="16" rx="2" />, <path key="b" d="M12 4v16" />]),
  download: svg(14, 2, [<path key="a" d="M12 3v12" />, <path key="b" d="m7 10 5 5 5-5" />, <path key="c" d="M5 21h14" />]),
  up: svg(14, 2.2, <path d="m18 15-6-6-6 6" />),
  down: svg(14, 2.2, <path d="m6 9 6 6 6-6" />),
  copy: svg(14, 2, [<rect key="a" x="9" y="9" width="12" height="12" rx="2" />, <path key="b" d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1" />]),
  check: svg(12, 3, <path d="m5 12 5 5 9-10" />),
  alert: svg(18, 2, [<path key="a" d="M12 9v4" />, <path key="b" d="M12 17h.01" />, <path key="c" d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />]),
  back: svg(14, 2, <path d="m15 18-6-6 6-6" />),
};

export type IconName = keyof typeof ICONS;

export function Icon({ name, className }: { name: IconName; className?: string }) {
  return <span className={className} aria-hidden="true" style={{ display: "inline-flex" }}>{ICONS[name]}</span>;
}
