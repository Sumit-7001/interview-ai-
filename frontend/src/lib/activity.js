// Local calendar dates keep late-night sessions on the day the user saw.
export function activityYear(today, interviews, logins) {
  const end = new Date(today.getFullYear(), today.getMonth(), today.getDate(), 12);
  const start = new Date(end);
  start.setFullYear(start.getFullYear() - 1);
  if (start.getMonth() === end.getMonth()) start.setDate(start.getDate() + 1);
  const days = new Map();
  for (const d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
    days.set(d.toDateString(), { date: new Date(d), practice: 0, interviews: 0, logins: 0 });
  }
  const lookup = stamp => stamp && days.get(new Date(stamp).toDateString());
  for (const stamp of logins || []) {
    const day = lookup(stamp);
    if (day) day.logins++;
  }
  for (const session of interviews || []) {
    const answers = session.answer_times ?? session.questions.filter(q => q.answer_text?.trim()).map(q => q.answered_at);
    if (!answers.length) continue;
    const finished = session.status === 'completed';
    const fallback = (finished && session.completed_at) || session.created_at;
    const active = new Set(answers.map(time => lookup(time || fallback)));
    const completion = finished && lookup(session.completed_at || answers.at(-1) || fallback);
    if (completion) active.add(completion);
    for (const day of active) {
      if (day) day[day === completion ? 'interviews' : 'practice']++;
    }
  }
  return Array.from(days.values(), day => ({ ...day, count: day.practice + day.interviews }));
}
