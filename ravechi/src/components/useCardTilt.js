import { useEffect } from 'react';

const CARDS = '.cat-card, .why-card, .testimonial-card, .product-card';
const MAX_DEG = 7;

/*
 * Tilts cards toward the pointer. One delegated listener covers every page,
 * including cards rendered later; index.css turns the variables into transforms.
 */
export default function useCardTilt() {
  useEffect(() => {
    const canTilt = window.matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
    let card = null;
    let box = null;

    const release = () => {
      card?.style.removeProperty('--rx');
      card?.style.removeProperty('--ry');
      card?.style.removeProperty('--px');
      card?.style.removeProperty('--py');
      card = null;
    };

    const handleMove = (e) => {
      if (!canTilt.matches) return;
      const next = e.target.closest?.(CARDS) ?? null;
      if (next !== card) {
        release();
        card = next;
        // Measured once, untilted: measuring while tilted would feed back
        if (card) {
          const r = card.getBoundingClientRect();
          box = { x: r.left + window.scrollX, y: r.top + window.scrollY, w: r.width, h: r.height };
        }
      }
      if (!card) return;
      const clamp = (n) => Math.max(-0.5, Math.min(0.5, n));
      const px = clamp((e.pageX - box.x) / box.w - 0.5);
      const py = clamp((e.pageY - box.y) / box.h - 0.5);
      card.style.setProperty('--ry', `${(px * 2 * MAX_DEG).toFixed(2)}deg`);
      card.style.setProperty('--rx', `${(-py * 2 * MAX_DEG).toFixed(2)}deg`);
      card.style.setProperty('--px', px.toFixed(3));
      card.style.setProperty('--py', py.toFixed(3));
    };

    document.addEventListener('pointermove', handleMove, { passive: true });
    document.documentElement.addEventListener('pointerleave', release);
    return () => {
      release();
      document.removeEventListener('pointermove', handleMove);
      document.documentElement.removeEventListener('pointerleave', release);
    };
  }, []);
}
