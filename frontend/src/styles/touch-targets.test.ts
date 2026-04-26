import { describe, it, expect } from 'vitest';
import {
  TOUCH_TARGET_MIN,
  TOUCH_TARGET_ABSOLUTE_MIN,
  INTERACTIVE_SPACING,
  touchTargetStyles,
  touchTargetCompactStyles,
  buttonBaseStyles,
  inputBaseStyles,
} from './touch-targets';

describe('Touch target constants (Req 6.7, 6.11)', () => {
  it('TOUCH_TARGET_MIN is 48px per Material Design', () => {
    expect(TOUCH_TARGET_MIN).toBe(48);
  });

  it('TOUCH_TARGET_ABSOLUTE_MIN is 44px per WCAG 2.5.5', () => {
    expect(TOUCH_TARGET_ABSOLUTE_MIN).toBe(44);
  });

  it('INTERACTIVE_SPACING is 8px between adjacent elements', () => {
    expect(INTERACTIVE_SPACING).toBe(8);
  });

  it('touchTargetStyles enforces 48px minimum', () => {
    expect(touchTargetStyles.minHeight).toBe(48);
    expect(touchTargetStyles.minWidth).toBe(48);
  });

  it('touchTargetCompactStyles enforces 44px absolute minimum', () => {
    expect(touchTargetCompactStyles.minHeight).toBe(44);
    expect(touchTargetCompactStyles.minWidth).toBe(44);
  });

  it('buttonBaseStyles includes touch target minimum', () => {
    expect(buttonBaseStyles.minHeight).toBe(48);
    expect(buttonBaseStyles.minWidth).toBe(48);
  });

  it('inputBaseStyles includes touch target minimum', () => {
    expect(inputBaseStyles.minHeight).toBe(48);
    expect(inputBaseStyles.minWidth).toBe(48);
  });
});
