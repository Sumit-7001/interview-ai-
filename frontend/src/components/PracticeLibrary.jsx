import { useState } from 'react';
import { ArrowRight, ChevronRight, Search, X } from 'lucide-react';
import { tracks, companies, topics } from '../data/dashboardTracks';
import Modal from './Modal';

const groups = { Tracks: tracks, Companies: companies, Topics: topics };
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
  const results = Object.entries(groups).flatMap(([name, items]) =>
    group !== 'All' && name !== group ? [] : items.filter(item =>
      [item.title, item.name, item.fullName, item.subtitle, item.desc, item.tag, item.domain, item.company_domain, item.defaultRole]
        .join(' ').toLowerCase().includes(query.toLowerCase().trim())
    ).map(item => ({ name, item }))
  );

  return (
    <Modal title="Practice library" onClose={onClose}>
      <div className="practice-library">
        <label>
          <Search size={18}/>
          <input data-search placeholder="Search tracks, companies or topics" aria-label="Search practice library"
            value={query} onChange={event => setQuery(event.target.value)}/>
          {query && <button aria-label="Clear search" onClick={() => setQuery('')}><X size={18}/></button>}
        </label>
        <div className="library-filters">
          {['All', ...Object.keys(groups)].map(name => (
            <button key={name} aria-pressed={group === name} onClick={() => setGroup(name)}>{name}</button>
          ))}
        </div>
        <div className="library-list">
          {results.map(({ name, item }) => (
            <button key={name + item.id} onClick={() => select(item)}>
              {item.Icon && <item.Icon className="topic-icon"/>}
              {item.Logo && <item.Logo className="library-logo"/>}
              <span>{item.title || item.name}<small>{item.desc || item.subtitle || item.fullName}</small></span>
              {item.count && <small>{item.count}</small>}
              <ChevronRight size={16}/>
            </button>
          ))}
          {!results.length && <p role="status">No matches. Try another keyword or choose All.</p>}
        </div>
      </div>
    </Modal>
  );
}
