import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer } from 'recharts';

export default function SkillRadar({ scores }) {
  return (
    <div className="skill-radar">
      <ResponsiveContainer width="100%" height={285}>
        <RadarChart data={scores} outerRadius="60%">
          <PolarGrid stroke="#d5dfef"/>
          <PolarAngleAxis dataKey="short" tick={{ fill: '#465875', fontSize: 11 }}/>
          <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false}/>
          <Radar dataKey="score" fill="#2555ee" stroke="#2555ee" strokeWidth={2}
            fillOpacity={.14} dot={{ r: 3, fill: '#2555ee' }} isAnimationActive={false}/>
        </RadarChart>
      </ResponsiveContainer>
      <ul>
        {scores.map(({ label, score }) => <li key={label}>{label} <strong>{score ?? '—'}</strong></li>)}
      </ul>
    </div>
  );
}
