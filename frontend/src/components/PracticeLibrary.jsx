import { useRef, useState } from 'react';
import { ArrowRight, ChevronRight, Search, X } from 'lucide-react';
import { tracks, companies, topics } from '../data/dashboardTracks';
import { roles } from '../data/jobRoles';
import { searchPractice } from '../lib/practiceSearch';
import Modal from './Modal';

const groups = {
  Tracks: tracks, Companies: companies, Topics: topics,
  Roles: roles.map(role => ({ id: role, name: role, defaultRole: role, desc: 'Role-based technical interview' })),
};
const quick = ['technical', 'behavioral', 'hr', 'resume'].map(id => tracks.find(t => t.id === id));

export function SectionTitle({ children, onClick, link }) {
  return (
    <div className="dash-section-title">
      <h2>{children}</h2>
      <button className="dash-link" onClick={onClick}>{link} <ArrowRight size={15}/></button>
    </div>
  );
}

export function QuickPractice({ open, select, resume }) {
  return (
    <section className="quick-practice">
      <SectionTitle onClick={() => open('Tracks')} link="All tracks">Quick practice</SectionTitle>
      <div className="quick-grid">
        {quick.map(item => (
          <button key={item.id} data-format={item.id} onClick={() => select(item)}>
            <span className="practice-glass">
              <i aria-hidden="true"/>
              <strong>{item.title}</strong>
              <small>{item.requiresResume && !resume ? 'Upload your resume' : item.desc}</small>
              <span className="practice-arrow" aria-hidden="true"><ArrowRight size={17}/></span>
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

export function PracticeOptions({ open, select }) {
  return (
    <div className="practice-options">
      <section>
        <SectionTitle onClick={() => open('Companies')} link="All companies">Practice by company</SectionTitle>
        <div className="company-grid">
          {companies.slice(0, 6).map(item => (
            <button key={item.id} onClick={() => select(item)} aria-label={item.name + ' ' + item.tag}>
              <item.Logo className="practice-logo"/>
              <small>{item.tag}</small>
            </button>
          ))}
        </div>
      </section>
      <section>
        <SectionTitle onClick={() => open('Topics')} link="All topics">Practice by topic</SectionTitle>
        <div className="topic-grid">
          {topics.slice(0, 6).map(item => (
            <button key={item.id} onClick={() => select(item)}>
              <item.Icon className="topic-icon"/><span>{item.name}<small>{item.subtitle}</small></span>
              <ChevronRight size={16}/>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}

export function PracticeLibrary({ tab, select, onClose }) {
  const [group, setGroup] = useState(tab);
  const [query, setQuery] = useState('');
  const input = useRef(null);
  const list = useRef(null);
  const results = searchPractice(groups, group, query);

  function resetSearch(value, nextGroup = group) {
    setQuery(value);
    setGroup(nextGroup);
    list.current.scrollTop = 0;
    input.current.focus();
  }

  function handleKeys(event) {
    if (event.nativeEvent.isComposing || event.altKey || event.ctrlKey || event.metaKey) return;
    const searching = event.target === input.current;
    if (!searching && !list.current.contains(event.target)) return;
    if (searching && event.key === 'Enter' && results.length) {
      event.preventDefault();
      select(results[0].item);
      return;
    }
    if (!['ArrowDown', 'ArrowUp'].includes(event.key) || !results.length) return;
    event.preventDefault();
    const buttons = Array.from(list.current.querySelectorAll('button'));
    const index = buttons.indexOf(event.target);
    const next = event.key === 'ArrowDown' ? index + 1 : searching ? buttons.length - 1 : index - 1;
    (buttons[next] || input.current).focus();
  }

  return (
    <Modal title="Practice library" onClose={onClose}>
      <div className="practice-library" onKeyDown={handleKeys}>
        <div className="library-search">
          <Search size={18}/>
          <input ref={input} data-search placeholder="Search tracks, companies, topics or roles" aria-label="Search practice library"
            value={query} onChange={event => resetSearch(event.target.value)}/>
          {query && <button aria-label="Clear search" onClick={() => resetSearch('')}><X size={18}/></button>}
        </div>
        <div className="library-filters" role="group" aria-label="Practice category">
          {['All', ...Object.keys(groups)].map(name => (
            <button key={name} aria-pressed={group === name} onClick={() => resetSearch(query, name)}>{name}</button>
          ))}
        </div>
        <div className="library-list" ref={list}>
          <p className="sr-only" role="status">{results.length} results. Use arrow keys to navigate and Enter to select.</p>
          {results.map(({ name, item }, index) => (
            <button key={name + item.id} onClick={() => select(item)} data-first={index === 0}>
              {item.Icon && <item.Icon className="topic-icon"/>}
              {item.Logo && <item.Logo className="library-logo"/>}
              <span>{item.title || item.name}<small>{item.desc || item.subtitle || item.tag}</small></span>
              <small>{name}</small>
              <ChevronRight size={16}/>
            </button>
          ))}
          {!results.length && <p>No matches. {group === 'All' ? 'Try another keyword.' : 'Choose All to search every category.'}</p>}
        </div>
      </div>
    </Modal>
  );
}
