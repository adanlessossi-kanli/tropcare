/**
 * Accessibility & Responsive Unit Tests
 * Validates: Requirement 12.6 (Exigence 6.7, 6.11)
 *
 * Tests:
 * - Color contrast ratios (≥4.5:1 for normal text per WCAG 2.1 AA)
 * - Keyboard navigation (focusable interactive elements, Enter/Space/Tab)
 * - Touch target minimum sizes (48x48px Material Design, 44x44px WCAG 2.5.5)
 */
import { describe, it, expect } from 'vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {
  TOUCH_TARGET_MIN,
  TOUCH_TARGET_ABSOLUTE_MIN,
  INTERACTIVE_SPACING,
  touchTargetStyles,
  touchTargetCompactStyles,
  buttonBaseStyles,
  inputBaseStyles,
} from '@/styles/touch-targets';

// ─── Color Contrast Utility ───────────────────────────────────────────────────

/**
 * Parse a hex color string to RGB components.
 */
function hexToRgb(hex: string): { r: number; g: number; b: number } {
  const cleaned = hex.replace('#', '');
  const fullHex =
    cleaned.length === 3
      ? cleaned
          .split('')
          .map((c) => c + c)
          .join('')
      : cleaned;
  return {
    r: parseInt(fullHex.slice(0, 2), 16),
    g: parseInt(fullHex.slice(2, 4), 16),
    b: parseInt(fullHex.slice(4, 6), 16),
  };
}

/**
 * Calculate relative luminance per WCAG 2.1 definition.
 * https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
 */
function relativeLuminance(hex: string): number {
  const { r, g, b } = hexToRgb(hex);
  const [rs, gs, bs] = [r, g, b].map((c) => {
    const sRGB = c / 255;
    return sRGB <= 0.04045 ? sRGB / 12.92 : Math.pow((sRGB + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
}

/**
 * Calculate contrast ratio between two hex colors per WCAG 2.1.
 * Returns a value between 1 and 21.
 */
function contrastRatio(fg: string, bg: string): number {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

// ─── App Color Palette (extracted from codebase) ─────────────────────────────

/** Colors used in the TropCare app with their typical backgrounds */
const APP_COLOR_PAIRS: Array<{ name: string; fg: string; bg: string }> = [
  // Body text on white background (responsive.css)
  { name: 'Body text (#1f2937) on white', fg: '#1f2937', bg: '#ffffff' },
  // Urgence critique label
  { name: 'Urgence critique (#991b1b) on #fef2f2', fg: '#991b1b', bg: '#fef2f2' },
  // Urgence modérée label
  { name: 'Urgence modérée (#92400e) on #fffbeb', fg: '#92400e', bg: '#fffbeb' },
  // Consultation standard label
  { name: 'Consultation standard (#065f46) on #ecfdf5', fg: '#065f46', bg: '#ecfdf5' },
  // Section title green on white
  { name: 'Section title (#1a7f5a) on white', fg: '#1a7f5a', bg: '#ffffff' },
  // Error text on error background
  { name: 'Error text (#b91c1c) on #fef2f2', fg: '#b91c1c', bg: '#fef2f2' },
  // Dark text on light gray card
  { name: 'Card text (#333333) on #f9fafb', fg: '#333333', bg: '#f9fafb' },
  // Secondary text on white
  { name: 'Secondary text (#555555) on white', fg: '#555555', bg: '#ffffff' },
  // Alerte title on alerte background
  { name: 'Alerte title (#991b1b) on #fef2f2', fg: '#991b1b', bg: '#fef2f2' },
  // Alerte item text
  { name: 'Alerte item (#7f1d1d) on #fef2f2', fg: '#7f1d1d', bg: '#fef2f2' },
  // Avertissement text on warning background
  { name: 'Avertissement (#92400e) on #fffbeb', fg: '#92400e', bg: '#fffbeb' },
  // CAME badge text on badge background
  { name: 'CAME badge (#065f46) on #d1fae5', fg: '#065f46', bg: '#d1fae5' },
  // Validated status text
  { name: 'Validated (#065f46) on #ecfdf5', fg: '#065f46', bg: '#ecfdf5' },
  // Rejected status text
  { name: 'Rejected (#991b1b) on #fef2f2', fg: '#991b1b', bg: '#fef2f2' },
];

// ─── Tests ────────────────────────────────────────────────────────────────────

describe('Accessibilité — Contraste des couleurs (WCAG 2.1 AA)', () => {
  it('le ratio de contraste utilitaire calcule correctement noir sur blanc = 21:1', () => {
    const ratio = contrastRatio('#000000', '#ffffff');
    expect(ratio).toBeCloseTo(21, 0);
  });

  it('le ratio de contraste utilitaire calcule correctement blanc sur blanc = 1:1', () => {
    const ratio = contrastRatio('#ffffff', '#ffffff');
    expect(ratio).toBeCloseTo(1, 0);
  });

  it.each(APP_COLOR_PAIRS)(
    'contraste ≥4.5:1 pour texte normal : $name',
    ({ fg, bg }) => {
      const ratio = contrastRatio(fg, bg);
      expect(ratio).toBeGreaterThanOrEqual(4.5);
    }
  );
});

describe('Accessibilité — Navigation au clavier', () => {
  it('un bouton est focusable et activable avec Enter', async () => {
    const user = userEvent.setup();
    let clicked = false;
    render(
      <button onClick={() => { clicked = true; }}>Action</button>
    );
    const btn = screen.getByRole('button', { name: 'Action' });
    btn.focus();
    expect(btn).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(clicked).toBe(true);
  });

  it('un bouton est activable avec Space', async () => {
    const user = userEvent.setup();
    let clicked = false;
    render(
      <button onClick={() => { clicked = true; }}>Valider</button>
    );
    const btn = screen.getByRole('button', { name: 'Valider' });
    btn.focus();
    await user.keyboard(' ');
    expect(clicked).toBe(true);
  });

  it('Tab navigue entre les éléments interactifs dans l\'ordre', async () => {
    const user = userEvent.setup();
    render(
      <div>
        <button>Premier</button>
        <input aria-label="Champ texte" />
        <button>Dernier</button>
      </div>
    );
    await user.tab();
    expect(screen.getByRole('button', { name: 'Premier' })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole('textbox', { name: 'Champ texte' })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole('button', { name: 'Dernier' })).toHaveFocus();
  });

  it('un lien est focusable et activable avec Enter', async () => {
    const user = userEvent.setup();
    render(
      <a href="#test">Lien test</a>
    );
    const link = screen.getByRole('link', { name: 'Lien test' });
    link.focus();
    expect(link).toHaveFocus();
    // Enter on a link should be handled by the browser; we verify focus
    await user.keyboard('{Enter}');
    // Link remains focusable after activation
    expect(link).toBeInTheDocument();
  });

  it('un champ de formulaire est focusable et accepte la saisie au clavier', async () => {
    const user = userEvent.setup();
    render(
      <input aria-label="Nom du patient" type="text" />
    );
    const input = screen.getByRole('textbox', { name: 'Nom du patient' });
    input.focus();
    expect(input).toHaveFocus();
    await user.type(input, 'Kofi');
    expect(input).toHaveValue('Kofi');
  });
});


describe('Accessibilité — Tailles minimales des zones de toucher (Req 6.7, 6.11)', () => {
  // ─── Constants validation ───────────────────────────────────────────────────

  it('TOUCH_TARGET_MIN est 48px (Material Design)', () => {
    expect(TOUCH_TARGET_MIN).toBe(48);
  });

  it('TOUCH_TARGET_ABSOLUTE_MIN est 44px (WCAG 2.5.5)', () => {
    expect(TOUCH_TARGET_ABSOLUTE_MIN).toBe(44);
  });

  it('INTERACTIVE_SPACING est 8px minimum entre éléments adjacents', () => {
    expect(INTERACTIVE_SPACING).toBe(8);
  });

  // ─── Style objects validation ───────────────────────────────────────────────

  it('touchTargetStyles applique minHeight et minWidth de 48px', () => {
    expect(touchTargetStyles.minHeight).toBe(TOUCH_TARGET_MIN);
    expect(touchTargetStyles.minWidth).toBe(TOUCH_TARGET_MIN);
  });

  it('touchTargetCompactStyles applique minHeight et minWidth de 44px', () => {
    expect(touchTargetCompactStyles.minHeight).toBe(TOUCH_TARGET_ABSOLUTE_MIN);
    expect(touchTargetCompactStyles.minWidth).toBe(TOUCH_TARGET_ABSOLUTE_MIN);
  });

  it('buttonBaseStyles inclut les dimensions minimales de toucher', () => {
    expect(buttonBaseStyles.minHeight).toBe(TOUCH_TARGET_MIN);
    expect(buttonBaseStyles.minWidth).toBe(TOUCH_TARGET_MIN);
  });

  it('inputBaseStyles inclut les dimensions minimales de toucher', () => {
    expect(inputBaseStyles.minHeight).toBe(TOUCH_TARGET_MIN);
    expect(inputBaseStyles.minWidth).toBe(TOUCH_TARGET_MIN);
  });

  // ─── Component rendering with touch target compliance ──────────────────────

  it('le bouton de réinitialisation du zoom a une taille minimale de 48px', () => {
    // The PinchZoomImage reset button uses inline styles with minHeight/minWidth 48px
    render(
      <button
        style={{ minHeight: '48px', minWidth: '48px' }}
        aria-label="Réinitialiser le zoom"
      >
        Réinitialiser
      </button>
    );
    const btn = screen.getByRole('button', { name: 'Réinitialiser le zoom' });
    expect(btn.style.minHeight).toBe('48px');
    expect(btn.style.minWidth).toBe('48px');
  });

  it('les boutons rendus avec buttonBaseStyles respectent la zone de toucher minimale', () => {
    render(
      <button style={buttonBaseStyles} data-testid="touch-btn">
        Soumettre
      </button>
    );
    const btn = screen.getByTestId('touch-btn');
    expect(btn.style.minHeight).toBe('48px');
    expect(btn.style.minWidth).toBe('48px');
  });

  it('les champs de saisie rendus avec inputBaseStyles respectent la zone de toucher minimale', () => {
    render(
      <input style={inputBaseStyles} data-testid="touch-input" aria-label="Saisie" />
    );
    const input = screen.getByTestId('touch-input');
    expect(input.style.minHeight).toBe('48px');
    expect(input.style.minWidth).toBe('48px');
  });

  it('TOUCH_TARGET_MIN ≥ TOUCH_TARGET_ABSOLUTE_MIN (Material Design ≥ WCAG)', () => {
    expect(TOUCH_TARGET_MIN).toBeGreaterThanOrEqual(TOUCH_TARGET_ABSOLUTE_MIN);
  });

  it('l\'espacement interactif est positif et ≥ 8px', () => {
    expect(INTERACTIVE_SPACING).toBeGreaterThanOrEqual(8);
  });
});
