import React, { useEffect, useRef } from 'react';

/*
 * Pure-CSS 3D still life of what Ravechi supplies. Units are em, so the whole
 * scene scales with .scene's font-size. y is the height of a box's base above
 * the platform; z points toward the viewer. The camera only ever sees the
 * front, right and top of each box, so only those faces are rendered.
 */
const em = (n) => `${n}em`;
const at = (x, y, z) => `translate3d(${em(x)}, ${em(-y)}, ${em(z)})`;

function Box({ w, h, d, x = 0, y = 0, z = 0, turn = 0, color, front, top }) {
  const face = (fw, fh) => ({ width: em(fw), height: em(fh), left: em(-fw / 2), top: em(-fh / 2) });
  return (
    <div
      className="box"
      style={{ '--c': color, transform: `${at(x, y + h / 2, z)} rotateY(${turn}deg)` }}
    >
      <div className="box__face box__face--front" style={{ ...face(w, h), transform: `translateZ(${em(d / 2)})` }}>{front}</div>
      <div className="box__face box__face--right" style={{ ...face(d, h), transform: `rotateY(90deg) translateZ(${em(w / 2)})` }} />
      <div className="box__face box__face--top" style={{ ...face(w, d), transform: `rotateX(90deg) translateZ(${em(h / 2)})` }}>{top}</div>
    </div>
  );
}

// A group standing on the platform; `order` staggers the drop-in.
function Item({ x, z, turn = 0, order, children }) {
  return (
    <div className="scene__item" style={{ transform: `${at(x, 0, z)} rotateY(${turn}deg)` }}>
      <div className="scene__drop" style={{ animationDelay: `${0.35 + order * 0.12}s` }}>{children}</div>
    </div>
  );
}

const INKS = ['#00a9ec', '#ec008c', '#ffd600', '#33302f'];

export default function HeroScene() {
  const sceneRef = useRef(null);

  // Turn the scene a little toward the pointer
  useEffect(() => {
    const scene = sceneRef.current;
    const hero = scene.closest('.hero');
    const canTilt = window.matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');

    const handleMove = (e) => {
      if (!canTilt.matches) return;
      const r = hero.getBoundingClientRect();
      scene.style.setProperty('--mx', ((e.clientX - r.left) / r.width - 0.5).toFixed(3));
      scene.style.setProperty('--my', ((e.clientY - r.top) / r.height - 0.5).toFixed(3));
    };
    const handleLeave = () => {
      scene.style.setProperty('--mx', 0);
      scene.style.setProperty('--my', 0);
    };
    // Don't animate while scrolled out of view
    const observer = new IntersectionObserver(([entry]) => {
      scene.classList.toggle('is-paused', !entry.isIntersecting);
    });

    hero.addEventListener('pointermove', handleMove);
    hero.addEventListener('pointerleave', handleLeave);
    observer.observe(scene);
    return () => {
      hero.removeEventListener('pointermove', handleMove);
      hero.removeEventListener('pointerleave', handleLeave);
      observer.disconnect();
    };
  }, []);

  return (
    <div className="scene" ref={sceneRef} aria-hidden="true">
      <div className="scene__camera">
        <div className="scene__sway">
          <div className="scene__shadow" />
          <Box w={22} h={0.8} d={16} y={-0.8} color="#eef3fa" />

          {/* Printer */}
          <Item x={-5.4} z={-3} order={0}>
            <div className="box" style={{ transform: `${at(0, 5.6, -2)} rotateX(-14deg)` }}>
              <div className="box__face scene__paper" style={{ width: em(4.6), height: em(5), left: em(-2.3), top: em(-2.5) }} />
            </div>
            <Box w={8} h={3.4} d={6} color="#33476b" front={<span className="scene__slot" />} />
            <Box w={7.2} h={0.9} d={5} y={3.4} color="#4a6190" front={<span className="scene__led" />} />
            <Box w={5.6} h={0.3} d={3.2} y={0.5} z={4.4} color="#4a6190" />
            <Box w={4.6} h={0.12} d={3} y={0.8} z={4.5} color="#ffffff" top={<span className="scene__print" />} />
          </Item>

          {/* Laptop */}
          <Item x={5.6} z={-2.6} turn={-8} order={1}>
            <div className="box" style={{ transform: `${at(0, 0.35, -2.3)} rotateX(-14deg)` }}>
              <Box
                w={7.4} h={4.8} d={0.25} color="#c3cfdf"
                front={<span className="scene__screen"><img src="/logo.jpg" alt="" /></span>}
              />
            </div>
            <Box w={7.4} h={0.35} d={4.8} color="#c3cfdf" top={<span className="scene__keys" />} />
          </Item>

          {/* Notebooks */}
          <Item x={-6} z={5} order={2}>
            <Box w={5.6} h={0.9} d={3.8} color={INKS[0]} turn={6} />
            <Box w={5.4} h={0.8} d={3.6} y={0.9} color="#f5a623" turn={-5} />
            <Box w={5} h={0.7} d={3.4} y={1.7} color="#ffffff" turn={10} />
          </Item>

          {/* Toner cartridges */}
          <Item x={1.4} z={5.6} order={3}>
            {INKS.map((ink, i) => (
              <React.Fragment key={ink}>
                <Box w={1.35} h={2.7} d={1.8} x={(i - 1.5) * 1.75} color={ink} />
                <Box w={0.8} h={0.4} d={0.9} x={(i - 1.5) * 1.75} y={2.7} color="#f4f7fb" />
              </React.Fragment>
            ))}
          </Item>

          {/* Cleaning spray */}
          <Item x={8.6} z={5.8} turn={20} order={4}>
            <Box w={2} h={3} d={1.5} color="#2bb8a3" front={<span className="scene__label" />} />
            <Box w={0.8} h={0.9} d={0.8} y={3} color="#f4f7fb" />
            <Box w={2} h={0.7} d={0.9} x={-0.4} y={3.9} color="#e8505b" />
          </Item>
        </div>
      </div>
    </div>
  );
}
