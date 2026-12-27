import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { activityYear } from '../lib/activity';

const colors = ['#202322', '#205633', '#258641', '#30b950', '#49e56a'];
const format = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
const month = new Intl.DateTimeFormat('en-US', { month: 'short' });

function toWeeks(days) {
  const padded = [...Array(days[0].date.getDay()).fill(null), ...days];
  const weeks = [];
  for (let i = 0; i < padded.length; i += 7) weeks.push(padded.slice(i, i + 7));
  return weeks;
}

export default function PracticeActivity({ today, interviews, logins }) {
  const days = useMemo(() => activityYear(today, interviews, logins), [today, interviews, logins]);
  const grid = useRef(null);
  const [selected, select] = useState(null);
  const [hovered, hover] = useState(null);
  useLayoutEffect(() => {
    const calendar = grid.current;
    if (calendar) calendar.scrollLeft = calendar.scrollWidth;
  }, [days]);

  function scrollMonths(direction) {
    const calendar = grid.current;
    calendar.scrollBy({ left: direction * calendar.clientWidth * 0.8 });
  }

  if (!interviews) return <section className="dash-panel activity">Practice history unavailable.</section>;

  const weeks = toWeeks(days);
  const chosen = days.includes(selected) ? selected : days.at(-1);
  const day = days.includes(hovered) ? hovered : chosen;
  const active = days.filter(d => d.count).length;
  function move(event, date) {
    const step = { ArrowRight: 7, ArrowLeft: -7, ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    grid.current.querySelectorAll('button')[days.indexOf(date) + step]?.focus();
  }

  return <section className="dash-panel activity" aria-label="Practice activity">
    <div className="activity-heading">
      <h2><strong>{active}</strong> active {active === 1 ? 'day' : 'days'}</h2>
      <div className="activity-nav">
        Last 12 months
        <button aria-label="Earlier dates" onClick={() => scrollMonths(-1)}><ChevronLeft size={14}/></button>
        <button aria-label="Later dates" onClick={() => scrollMonths(1)}><ChevronRight size={14}/></button>
      </div>
    </div>
    <div className="activity-calendar" ref={grid} onPointerLeave={() => hover(null)}>
      <div className="activity-grid">
        {weeks.map((week, i) => {
          const first = week.find(d => d?.date.getDate() === 1);
          const label = first || (i === 0 && !weeks.slice(1, 4).flat().some(d => d?.date.getDate() === 1) && week.find(Boolean));
          return <div className="activity-week" key={i}>
            <span>{label && i < weeks.length - 2 && month.format(label.date)}</span>
            {week.map((d, j) => d ? <button key={j}
              aria-label={format.format(d.date) + ', ' + d.interviews + ' completed interviews, ' + d.practice + ' practice sessions' + (Array.isArray(logins) ? ', ' + d.logins + ' logins' : '')}
              aria-pressed={d === chosen} data-preview={d === day}
              style={{ backgroundColor: colors[Math.min(4, d.count)] }}
              onPointerEnter={e => { if (e.pointerType === 'mouse') hover(d); }}
              onClick={() => select(d)} onFocus={() => { hover(null); select(d); }}
              tabIndex={d === chosen ? 0 : -1} onKeyDown={e => move(e, d)}/> : <span key={j}/>)}
          </div>;
        })}
      </div>
    </div>
    <div className="activity-scale">
      <time aria-live="polite">{format.format(day.date)}</time>
      <span>Less {colors.map(color => <i key={color} style={{ background: color }}/>)} More</span>
    </div>
  </section>;
}
