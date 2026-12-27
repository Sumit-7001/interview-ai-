const aliases = {
  os: 'operating system',
  dsa: 'data structures algorithms arrays trees linked lists',
  dbms: 'database management systems databases',
  oop: 'oops object oriented programming',
  ml: 'artificial intelligence',
  web: 'webdev javascript reactjs nodejs frontend backend fullstack',
  cloud: 'amazon web services cicd dev ops',
  hr: 'human resources',
  behavioral: 'behavioural',
  resume: 'cv curriculum vitae',
  networks: 'cn networking computer networking',
  technical: 'programming',
  systemdesign: 'architecture',
};

function normalize(value) {
  return value.replace(/([a-z])\.(?=[a-z]\b)/gi, '$1').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim()
    .replace(/\bbehavioural\b/g, 'behavioral')
    .replace(/\b(?:and|for|the)\b/g, ' ').replace(/ +/g, ' ').trim();
}

export function practiceSetup(item) {
  return {
    role: item.defaultRole || 'Software Engineer',
    type: item.type || item.interviewType || 'Technical',
    domain: item.domain || item.company_domain || '',
  };
}

export function searchPractice(groups, group, query) {
  const phrase = normalize(query);
  if (!phrase && query.trim()) return [];
  const terms = phrase.split(' ');
  const results = [];
  for (const [name, items] of Object.entries(groups)) {
    if (group !== 'All' && group !== name) continue;
    for (const item of items) {
      const title = normalize(item.title || item.name);
      const primary = [title, normalize(item.id), normalize(item.fullName || ''), title.replaceAll(' ', '')];
      const fields = [
        primary.join(' '),
        normalize([item.domain, item.company_domain, item.tag, aliases[item.id]].join(' ')),
        normalize([item.subtitle, item.desc, item.defaultRole, item.type, item.interviewType].join(' ')),
      ].map(field => field.split(' '));
      let rank = 0;
      if (phrase) {
        const weights = terms.map(term => fields.findIndex(words =>
          words.some(word => word === term || (term.length >= 2 && word.startsWith(term)))));
        if (weights.includes(-1)) continue;
        rank = title === phrase ? -1 : primary.includes(phrase) ? 0 : title.startsWith(phrase) ? 1 :
          2 + weights.reduce((sum, weight) => sum + weight, 0);
      }
      results.push({ name, item, rank });
    }
  }
  return results.sort((a, b) => a.rank - b.rank);
}
