import React, { useEffect, useState, useContext } from 'react';
import { ThemeContext } from '../components/themeStore';
import apiClient from '../api/client';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { BarChart2, Info } from 'lucide-react';

const CitizenTransparencyView = () => {
  const { ti, lang } = useContext(ThemeContext);
  const [rows, setRows] = useState([]);
  const [explain, setExplain] = useState(null);

  useEffect(() => {
    const load = async () => {
      try {
        const [rRes, eRes] = await Promise.all([
          apiClient.get('/api/analytics/transparency'),
          apiClient.get('/api/analytics/transparency/explain'),
        ]);
        setRows(rRes.data || []);
        setExplain(eRes.data || null);
      } catch (err) {
        console.error(err);
      }
    };
    load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
            <BarChart2 className="text-amber-500" />
            <span>{ti('nav.transparencyView')}</span>
          </h2>
        </div>
        <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-amber-500/10 text-amber-600 dark:text-amber-400 uppercase">
          {ti('oversight.demoBadge')}
        </span>
      </div>

      {explain && (
        <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 space-y-2">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-amber-500">
            <Info size={14} />
            <span>{ti('oversight.aiSynthesisTitle')}</span>
          </div>
          <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed">
            {lang === 'kn' ? explain.summary_kn : explain.summary_en}
          </p>
        </div>
      )}

      <div className="bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-2xl p-5">
        <div className="h-72 w-full text-xs">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#cbd5e1" className="opacity-30" />
              <XAxis dataKey="office_name" tickLine={false} axisLine={false} />
              <YAxis tickLine={false} axisLine={false} />
              <Tooltip />
              <Bar dataKey="risk_score" name="Risk Index (0-100)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};

export default CitizenTransparencyView;
