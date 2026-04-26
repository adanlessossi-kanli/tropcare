'use client';

import React from 'react';
import { usePinchZoom } from '@/hooks/usePinchZoom';

interface PinchZoomImageProps {
  src: string;
  alt: string;
  style?: React.CSSProperties;
}

/**
 * PinchZoomImage — Image component with pinch-to-zoom for medical images and documents.
 * Requirement: 6.9
 */
export default function PinchZoomImage({ src, alt, style }: PinchZoomImageProps) {
  const { handlers, state, resetZoom, style: zoomStyle } = usePinchZoom({ minScale: 1, maxScale: 5 });

  return (
    <div
      {...handlers}
      style={{
        overflow: 'hidden',
        position: 'relative',
        touchAction: 'pan-y',
        ...style,
      }}
    >
      <img
        src={src}
        alt={alt}
        style={{
          ...zoomStyle,
          maxWidth: '100%',
          height: 'auto',
          display: 'block',
        }}
        draggable={false}
      />
      {state.scale > 1 && (
        <button
          onClick={resetZoom}
          style={{
            position: 'absolute',
            top: '8px',
            right: '8px',
            minHeight: '48px',
            minWidth: '48px',
            padding: '8px 16px',
            backgroundColor: 'rgba(0,0,0,0.6)',
            color: '#fff',
            border: 'none',
            borderRadius: '6px',
            fontSize: '13px',
            cursor: 'pointer',
          }}
          aria-label="Réinitialiser le zoom"
        >
          Réinitialiser
        </button>
      )}
    </div>
  );
}
