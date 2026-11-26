/**
 * A phone or tablet: a touch screen is the main way in. `(pointer: coarse)` alone is not enough: Samsung's Galaxy
 * phones (an S Pen digitiser, mouse support for DeX) report `pointer: fine` and `hover: hover`, like a laptop.
 */
export const PHONE = typeof matchMedia !== 'undefined' && (
  matchMedia('(pointer: coarse)').matches
  || (navigator.maxTouchPoints > 0 && /Android|Mobi|iPhone|iPad/i.test(navigator.userAgent)));
