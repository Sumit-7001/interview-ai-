import { useLayoutEffect, useRef } from 'react';

const route = 'M5 203 C157 288 290 131 216 119 C155 108 106 234 266 237 Q342 238 439 184';

export default function PaperFlight() {
  const path = useRef(null);
  const reveal = useRef(null);
  const plane = useRef(null);

  useLayoutEffect(() => {
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (motion.matches) return;
    const line = path.current;
    const mask = reveal.current;
    const flyer = plane.current;
    const length = line.getTotalLength();
    const svg = line.ownerSVGElement;
    let matrix;
    let frame;
    let start;
    // Account for the shorter trail on phones without stretching the plane.
    function measure() {
      matrix = svg.getScreenCTM().inverse().multiply(line.getScreenCTM());
    }
    function point(distance) {
      return line.getPointAtLength(distance).matrixTransform(matrix);
    }
    function finish() {
      cancelAnimationFrame(frame);
      mask.removeAttribute('stroke-dasharray');
      flyer.removeAttribute('transform');
      flyer.removeAttribute('opacity');
      observer.disconnect();
    }
    function fly(now) {
      start ??= now;
      const t = Math.min(1, (now - start) / 2400);
      if (t === 1 || motion.matches) return finish();
      const progress = t * t * (3 - 2 * t);
      const distance = length * progress;
      const pos = point(distance);
      const ahead = point(Math.min(length, distance + 2));
      const behind = point(Math.max(0, distance - 2));
      // The drawn nose points 35 degrees above the horizontal.
      const angle = Math.atan2(ahead.y - behind.y, ahead.x - behind.x) * 180 / Math.PI + 35;
      const approach = Math.max(0, (progress - .68) / .32);
      const land = approach * approach * (3 - 2 * approach);
      const size = .16 + .14 * progress + .7 * land;
      const x = pos.x + (450 - point(length).x) * land;
      const y = pos.y + 9 * land;
      mask.setAttribute('stroke-dasharray', distance + ' ' + (length + 1));
      flyer.setAttribute('opacity', Math.min(1, t * 9));
      flyer.setAttribute('transform', 'translate(' + x + ' ' + y + ') rotate(' + angle * (1 - land) + ') scale(' + size + ') translate(-450 -193)');
      frame = requestAnimationFrame(fly);
    }
    const observer = new ResizeObserver(measure);
    observer.observe(svg);
    measure();
    mask.setAttribute('stroke-dasharray', '0 ' + (length + 1));
    flyer.setAttribute('opacity', '0');
    frame = requestAnimationFrame(fly);
    return finish;
  }, []);

  return (
    <svg className="paper-flight" viewBox="0 0 700 260" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="flight-trail">
          <stop stopColor="#2275ee" stopOpacity="0"/>
          <stop offset=".38" stopColor="#2583fa" stopOpacity=".65"/>
          <stop offset="1" stopColor="#115cdf"/>
        </linearGradient>
        <linearGradient id="flight-wing" x2="1" y2=".65">
          <stop stopColor="#69aeff"/>
          <stop offset="1" stopColor="#1059fa"/>
        </linearGradient>
        <linearGradient id="flight-fold" x2=".8" y2=".35">
          <stop stopColor="#227bff"/>
          <stop offset=".65" stopColor="#003cdb"/>
          <stop offset="1" stopColor="#0029a8"/>
        </linearGradient>
        <linearGradient id="flight-light" x2="1" y2="0">
          <stop stopColor="#b1ceff"/>
          <stop offset="1" stopColor="#498cff"/>
        </linearGradient>
        <mask id="flight-reveal" maskUnits="userSpaceOnUse" x="0" y="0" width="700" height="260">
          <path ref={reveal} d={route} fill="none" stroke="white" strokeWidth="5"/>
        </mask>
      </defs>
      <g className="flight-trail">
        <path ref={path} d={route} mask="url(#flight-reveal)"
          fill="none" stroke="url(#flight-trail)" strokeWidth="2.1" strokeDasharray="6 6" strokeLinecap="round"/>
      </g>
      <g ref={plane}>
        <g className="flight-plane">
          <path fill="url(#flight-wing)" d="M394 95 696 23 445 131Z"/>
          <path fill="url(#flight-fold)" d="M445 131 696 23 450 193Z"/>
          <path fill="#051e78" d="M450 193 480 137 552 139Z"/>
          <path fill="url(#flight-fold)" d="M480 137 696 23 569 178Z"/>
          <path fill="url(#flight-light)" d="M480 137 696 23 535 154Z"/>
          <path fill="none" stroke="#d1e4ff" strokeOpacity=".68" strokeWidth="1.4" d="M445 131 450 193 480 137 535 154"/>
        </g>
      </g>
    </svg>
  );
}
