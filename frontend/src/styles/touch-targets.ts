/**
 * Touch target sizing and spacing constants.
 * Requirements: 6.7 (48x48px min, 44x44px absolute min), 6.11 (8px spacing)
 */
import type { CSSProperties } from 'react';

/** Minimum touch target size per Material Design (48px) */
export const TOUCH_TARGET_MIN = 48;

/** Absolute minimum per WCAG 2.5.5 (44px) */
export const TOUCH_TARGET_ABSOLUTE_MIN = 44;

/** Minimum spacing between adjacent interactive elements (8px) */
export const INTERACTIVE_SPACING = 8;

/** Base interactive element styles ensuring touch target compliance */
export const touchTargetStyles: CSSProperties = {
  minHeight: TOUCH_TARGET_MIN,
  minWidth: TOUCH_TARGET_MIN,
  boxSizing: 'border-box',
};

/** Compact interactive element styles (absolute minimum) */
export const touchTargetCompactStyles: CSSProperties = {
  minHeight: TOUCH_TARGET_ABSOLUTE_MIN,
  minWidth: TOUCH_TARGET_ABSOLUTE_MIN,
  boxSizing: 'border-box',
};

/** Spacing style for adjacent interactive elements */
export const interactiveSpacing: CSSProperties = {
  gap: `${INTERACTIVE_SPACING}px`,
};

/** Button base styles with touch target compliance */
export const buttonBaseStyles: CSSProperties = {
  ...touchTargetStyles,
  padding: '12px 24px',
  fontSize: '16px',
  cursor: 'pointer',
  border: 'none',
  borderRadius: '6px',
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
};

/** Input base styles with touch target compliance */
export const inputBaseStyles: CSSProperties = {
  ...touchTargetStyles,
  padding: '12px',
  fontSize: '16px',
  border: '1px solid #ccc',
  borderRadius: '6px',
};
