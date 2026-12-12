import { useRef } from 'react';
import './FluidGlassCard.css';

/**
 * Translucent fluid-glass surface with cursor-reactive liquid specular sheen.
 */
export default function FluidGlassCard({ children, className = '' }) {
  const cardRef = useRef(null);

  const handlePointerMove = event => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / Math.max(1, rect.width)) * 100;
    const y = ((event.clientY - rect.top) / Math.max(1, rect.height)) * 100;
    el.style.setProperty('--fg-x', `${x.toFixed(2)}%`);
    el.style.setProperty('--fg-y', `${y.toFixed(2)}%`);
    el.style.setProperty('--fg-active', '1');
  };

  const handlePointerLeave = () => {
    const el = cardRef.current;
    if (!el) return;
    el.style.setProperty('--fg-active', '0');
  };

  return (
    <div
      ref={cardRef}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      className={`fluid-glass-card${className ? ` ${className}` : ''}`}
    >
      <div className="fluid-glass-card__liquid" aria-hidden="true" />
      <div className="fluid-glass-card__refract" aria-hidden="true" />
      <div className="fluid-glass-card__body">{children}</div>
    </div>
  );
}
