import test from 'node:test';
import assert from 'node:assert/strict';
import { activityYear } from '../src/lib/activity.js';

const today = new Date(2026, 11, 27);
const yesterday = new Date(2026, 11, 26, 23, 55);
const answer = answered_at => ({ answer_text: 'A', answered_at });
test('sign-ins and empty sessions never light a day', () => {
  const days = activityYear(today, [{questions:[{answer_text:' '}],created_at:today}], [today,today]);
  assert.equal(days.at(-1).logins, 2);
  assert.equal(days.at(-1).count, 0);
  assert.equal(days.length, 365);
});
test('count distinct sessions per local day across midnight', () => {
  const days = activityYear(today, [
    {questions:[answer(yesterday),answer(today),answer(today)],status:'completed',completed_at:today},
    {questions:[answer(today),answer(today)]},
    {questions:[answer(null)],status:'completed',completed_at:today}
  ], []);
  assert.equal(days.at(-2).practice, 1);
  assert.equal(days.at(-1).interviews, 2);
  assert.equal(days.at(-1).practice, 1);
  assert.equal(days.at(-1).count, 3);
});
test('include leap day', () => {
  const days = activityYear(new Date(2024,1,29), [], []);
  assert.equal(days.length, 366);
  assert.equal(days[0].date.getMonth(), 2);
});
