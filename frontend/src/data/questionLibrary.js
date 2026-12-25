import { bookmarkKey } from './bookmarks';
import {
  DOMAINS, DATA_ANALYST_COMPANIES, DEV_COMPANIES, DATA_ANALYST_68_QUESTIONS,
  ALL_DATA_ANALYST_QUESTIONS, ALL_FRONTEND_QUESTIONS, ALL_FULL_STACK_QUESTIONS, ALL_SWE_GENERAL_QUESTIONS,
} from './domainQuestionsData';

const labels = {
  'swe-general': 'Software Engineer', 'frontend-react': 'Frontend Developer',
  'backend-python': 'Backend Developer', 'ml-engineer': 'ML Engineer',
};
export const roles = DOMAINS.map((role, index) => ({ ...role, index, label: labels[role.id] || role.name }));
export const companies = DATA_ANALYST_COMPANIES;
export const documents = DEV_COMPANIES;

// Keep old saved IDs working even when an overview or company list repeats a seed.
const questionsByText = new Map();
const originalIds = new Map();
for (const group of [ALL_DATA_ANALYST_QUESTIONS, ALL_SWE_GENERAL_QUESTIONS, ALL_FRONTEND_QUESTIONS, ALL_FULL_STACK_QUESTIONS]) {
  for (const rows of Object.values(group)) {
    for (const row of rows) {
      if (!questionsByText.has(row.question)) questionsByText.set(row.question, row);
      originalIds.set(row.id, questionsByText.get(row.question).id);
    }
  }
}
for (const row of DATA_ANALYST_68_QUESTIONS) originalIds.set(row.id, questionsByText.get(row.question).id);

export const questions = [...questionsByText.values()];
export { bookmarkKey };

export function loadBookmarks(key = bookmarkKey) {
  try {
    const ids = JSON.parse(localStorage.getItem(key) || '[]');
    return [...new Set(ids.map(id => originalIds.get(id) || id))];
  } catch {
    return [];
  }
}

// Roles without their own collection share relevant questions from the library.
const shared = {
  'data-scientist': ['acc-05', 'cog-06', 'amz-05', 'wip-05', 'amz-02', 'cap-06', 'acc-06', 'acc-07', 'tm-02', 'tm-01', 'amz-04', 'inf-03'],
  'backend-python': ['fs-02', 'fs-07', 'fs-03', 'fs-05', 'fs-08', 'fs-09', 'acc-07', 'swe-23', 'swe-24', 'swe-06', 'swe-08', 'swe-27'],
  'ml-engineer': ['acc-05', 'cog-06', 'tm-02', 'wip-05', 'cap-06', 'acc-07', 'amz-05', 'fs-11', 'fs-02', 'swe-19', 'swe-12', 'swe-13'],
  'product-manager': ['amz-03', 'amz-04', 'amz-05', 'amz-06', 'wip-04', 'amz-01', 'tm-07', 'swe-16', 'fe-10', 'fs-12'],
};

export const byRole = Object.fromEntries(roles.map(({ id }) => [
  id, shared[id] ? shared[id].map(key => questions.find(q => q.id === key)).filter(Boolean)
    : questions.filter(q => q.domain === id),
]));

export function findQuestions({ source, query, category, difficulty, sort }) {
  const term = query.trim().toLowerCase();
  const result = source.filter(q =>
    (!category || q.category === category) &&
    (!difficulty || q.difficulty === difficulty) &&
    (!term || [q.question, q.category, q.summary, q.answer, q.company].join(' ').toLowerCase().includes(term))
  );
  const rank = { Easy: 1, Medium: 2, Hard: 3 };
  if (sort === 'alpha') result.sort((a, b) => a.question.localeCompare(b.question));
  if (sort === 'easy' || sort === 'hard') {
    result.sort((a, b) => (rank[a.difficulty] - rank[b.difficulty]) * (sort === 'easy' ? 1 : -1));
  }
  return result;
}
