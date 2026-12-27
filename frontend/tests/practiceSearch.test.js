import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'vite';
import { practiceSetup, searchPractice } from '../src/lib/practiceSearch.js';
import { roles } from '../src/data/jobRoles.js';

const vite = await createServer({ server: { middlewareMode: true, ws: false, hmr: false, watch: null }, optimizeDeps: { noDiscovery: true } });
const { tracks, topics, companies } = await vite.ssrLoadModule('/src/data/dashboardTracks.js');
await vite.close();
const groups = { Tracks: tracks, Companies: companies, Topics: topics, Roles: roles.map(name => ({name, id:name, defaultRole:name})) };
const search = (query, group = 'All') => searchPractice(groups, group, query);
const first = query => search(query)[0]?.item;

test('exact names, synonyms, punctuation and multiword search', () => {
  for (const [query, id] of Object.entries({
    ' TCS ': 'tcs', 'data structures and algorithms': 'dsa', 'T.C.S.': 'tcs',
    'ML':'ml', 'os':'os', 'cv':'resume', 'résumé based':'resume', 'OOPs':'oop',
    'system design':'systemdesign', 'HR':'hr', 'behavioural':'behavioral',
    'python developer':'Python Developer', 'mixed':'mixed', 'TCS   analyst data':'tcs-da',
    'machine-learning':'ml', 'SQL indexing':'dbms', 'Tata Consultancy Services':'tcs',
  })) assert.equal(first(query)?.id, id, query);
  assert.equal(search('tcs')[0].name, 'Companies');
});
test('category scope, clear and no results', () => {
  assert.equal(search('tcs','Topics').length, 0);
  assert.equal(search('  ','Companies').length, companies.length);
  assert.equal(search('nonexistent xyz').length, 0);
  assert.equal(search('!!!').length, 0);
  for (const [group,items] of Object.entries(groups)) {
    for (const item of items) assert.equal(search(item.title || item.name, group)[0].item.id,item.id);
  }
});
test('setup keeps the requested company separate from general practice', () => {
  assert.deepEqual(practiceSetup(first('TCS data analyst')), {role:'Data Analyst', type:'Technical', domain:'TCS NQT / Digital'});
  assert.deepEqual(practiceSetup(first('data analyst')), {role:'Data Analyst', type:'Technical', domain:'Data Analyst'});
  assert.equal(practiceSetup(first('amazon')).domain,'Amazon SDE Track');
  assert.equal(practiceSetup(first('cv')).type,'Resume-Based');
  assert.equal(practiceSetup(first('react developer')).role,'React Developer');
});
