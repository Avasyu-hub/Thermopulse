// Isometric geometry for the flat cutaway. Pure drawing maths: no temperatures, costs or times here.
//
// World units: x runs to the right-down, y to the left-down, z up. Floor is x 0..10, y 0..8.
// Bedroom = x 0..6 (left), inner room = x 6..10 (right). Back walls are the planes x=0 and y=0.

export const VIEW_W = 1000;
export const VIEW_H = 770;
const S = 48; // pixels per world unit
const OX = 392;
const OY = 318;
const C = Math.cos(Math.PI / 6);

export const WALL_H = 4.4;
export const DIVIDER_X = 6;
export const DIVIDER_H = 1.5; // the interior wall is shown cut low, like an architect's cutaway
export const DOORWAY: [number, number] = [4.8, 6.6]; // y-range of the opening in the divider

export type P3 = [number, number, number];

/** world -> SVG coordinates */
export function iso([x, y, z]: P3): [number, number] {
  return [OX + (x - y) * C * S, OY + (x + y) * 0.5 * S - z * S];
}

/** world -> % of the scene box (for HTML overlays positioned on top of the SVG) */
export function pct(p: P3): { left: string; top: string } {
  const [sx, sy] = iso(p);
  return { left: `${(sx / VIEW_W) * 100}%`, top: `${(sy / VIEW_H) * 100}%` };
}

export function pts(list: P3[]): string {
  return list.map((p) => iso(p).map((v) => v.toFixed(1)).join(",")).join(" ");
}

/** Polygon point lists for the three visible faces of an axis-aligned box. */
export function boxFaces(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number) {
  return {
    top: pts([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]),
    left: pts([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]]), // face y = y1
    right: pts([[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]]), // face x = x1
  };
}

/** Darken/lighten a #rrggbb colour (used to shade box faces). */
export function shade(hex: string, f: number): string {
  const n = parseInt(hex.slice(1), 16);
  const ch = (v: number) => Math.max(0, Math.min(255, Math.round(v * f)));
  const r = ch((n >> 16) & 255), g = ch((n >> 8) & 255), b = ch(n & 255);
  return `#${((r << 16) | (g << 8) | b).toString(16).padStart(6, "0")}`;
}

// Where things are, so overlays (tags, arrows) can point at them.
export const ANCHORS = {
  bedroom: {
    window: [0, 2.7, 3.0] as P3,
    door: [4.8, 0, 0.3] as P3,
    heater: [0.4, 0.65, 1.2] as P3,
    bed: [2.3, 2.6, 1.3] as P3,
    sensor: [3.9, 0, 2.2] as P3,
    label: [2.2, 7.3, 0] as P3,
  },
  inner: {
    door: [DIVIDER_X, 5.7, 0.3] as P3,
    heater: [9.3, 3.4, 1.2] as P3,
    bed: [8.2, 2.7, 0.6] as P3,
    sensor: [7.6, 0, 2.2] as P3,
    label: [8.4, 6.6, 0] as P3,
  },
  cardBedroom: [2.0, 0, WALL_H] as P3,
  cardInner: [9.0, 0, WALL_H] as P3,
};
