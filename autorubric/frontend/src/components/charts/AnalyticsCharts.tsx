'use client';

import { BarChart3, PieChart, TrendingUp } from 'lucide-react';
import type {
  EvaluationTimePoint,
  GradeDistribution,
  ScoreTrendPoint,
} from '@/lib/api/schemas';

function ChartEmptyState({
  title,
  message,
  icon: Icon,
}: {
  title: string;
  message: string;
  icon: React.ComponentType<{ className?: string }>;
}) {
  return (
    <div className="h-52 rounded-xl border border-dashed border-zinc-200 bg-zinc-50/70 flex flex-col items-center justify-center text-center px-6">
      <div className="w-9 h-9 rounded-lg bg-white border border-zinc-200 text-zinc-400 flex items-center justify-center mb-2.5">
        <Icon className="w-4 h-4" />
      </div>
      <p className="text-xs font-medium text-zinc-700">{title}</p>
      <p className="text-[11px] text-zinc-500 mt-1 max-w-xs">{message}</p>
    </div>
  );
}

export function EvaluationsOverTimeChart({ data }: { data: EvaluationTimePoint[] }) {
  if (!data || data.length === 0) {
    return (
      <ChartEmptyState
        icon={BarChart3}
        title="No evaluation activity yet"
        message="Analytics will appear after papers are evaluated."
      />
    );
  }

  const maxCount = Math.max(...data.map((d) => d.count), 1);
  const width = 460;
  const height = 200;
  const padLeft = 32;
  const padRight = 14;
  const padTop = 18;
  const padBottom = 34;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;
  const step = chartW / data.length;
  const barW = Math.min(36, Math.max(12, step * 0.55));

  return (
    <div className="w-full">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-52 overflow-visible"
        role="img"
        aria-label="Papers evaluated over time bar chart"
      >
        {[0, 0.5, 1].map((ratio) => {
          const y = padTop + chartH * (1 - ratio);
          const tickVal = Math.round(maxCount * ratio);
          return (
            <g key={ratio}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="#e4e4e7"
                strokeDasharray={ratio === 0 ? undefined : '3 3'}
              />
              <text
                x={padLeft - 6}
                y={y + 3}
                textAnchor="end"
                className="fill-zinc-400 text-[10px]"
              >
                {tickVal}
              </text>
            </g>
          );
        })}

        {data.map((point, idx) => {
          const barH = Math.max(4, (point.count / maxCount) * chartH);
          const x = padLeft + idx * step + (step - barW) / 2;
          const y = padTop + chartH - barH;
          const labelDate = point.date.slice(5);
          return (
            <g key={point.date}>
              <title>{`${point.date}: ${point.count} paper(s)${point.average_score !== null ? `, avg ${point.average_score}%` : ''}`}</title>
              <rect
                x={x}
                y={y}
                width={barW}
                height={barH}
                rx={4}
                className="fill-zinc-900 hover:fill-zinc-700 transition-colors"
              />
              <text
                x={x + barW / 2}
                y={y - 5}
                textAnchor="middle"
                className="fill-zinc-600 text-[10px] font-medium"
              >
                {point.count}
              </text>
              <text
                x={x + barW / 2}
                y={height - 12}
                textAnchor="middle"
                className="fill-zinc-500 text-[10px]"
              >
                {labelDate}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

const GRADE_META: {
  key: keyof GradeDistribution;
  label: string;
  barClass: string;
  dotClass: string;
}[] = [
  { key: 'FULL_CREDIT', label: 'FULL_CREDIT', barClass: 'bg-emerald-500', dotClass: 'bg-emerald-500' },
  { key: 'PARTIAL_CREDIT', label: 'PARTIAL_CREDIT', barClass: 'bg-amber-400', dotClass: 'bg-amber-400' },
  { key: 'MISCONCEPTION', label: 'MISCONCEPTION', barClass: 'bg-orange-500', dotClass: 'bg-orange-500' },
  { key: 'NO_CREDIT', label: 'NO_CREDIT', barClass: 'bg-zinc-400', dotClass: 'bg-zinc-400' },
];

export function GradeDistributionChart({ distribution }: { distribution: GradeDistribution }) {
  const total =
    distribution.FULL_CREDIT +
    distribution.PARTIAL_CREDIT +
    distribution.MISCONCEPTION +
    distribution.NO_CREDIT;

  if (total === 0) {
    return (
      <ChartEmptyState
        icon={PieChart}
        title="No criterion grades yet"
        message="Analytics will appear after papers are evaluated."
      />
    );
  }

  return (
    <div className="space-y-4 py-1">
      {/* Stacked distribution bar */}
      <div
        className="h-3.5 w-full rounded-full overflow-hidden bg-zinc-100 flex"
        role="img"
        aria-label="Criterion grade distribution stacked bar"
      >
        {GRADE_META.map((item) => {
          const count = distribution[item.key];
          if (count <= 0) return null;
          const pct = (count / total) * 100;
          return (
            <div
              key={item.key}
              style={{ width: `${pct}%` }}
              className={`${item.barClass} h-full`}
              title={`${item.label}: ${count} (${pct.toFixed(1)}%)`}
            />
          );
        })}
      </div>

      {/* Individual Breakdown Bars */}
      <div className="space-y-3">
        {GRADE_META.map((item) => {
          const count = distribution[item.key];
          const pct = Math.round((count / total) * 100);
          return (
            <div key={item.key} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2 font-medium text-zinc-700">
                  <span className={`w-2.5 h-2.5 rounded-full ${item.dotClass}`} />
                  <span>{item.label}</span>
                </div>
                <span className="text-zinc-500 tabular-nums">
                  {count} <span className="text-zinc-400">({pct}%)</span>
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-zinc-100 overflow-hidden">
                <div
                  style={{ width: `${pct}%` }}
                  className={`h-full rounded-full ${item.barClass}`}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function AverageScoreTrendChart({ points }: { points: ScoreTrendPoint[] }) {
  const validPoints = (points || []).filter((p) => typeof p.percentage === 'number');

  if (validPoints.length === 0) {
    return (
      <ChartEmptyState
        icon={TrendingUp}
        title="No score trend yet"
        message="Analytics will appear after papers are evaluated."
      />
    );
  }

  const width = 460;
  const height = 200;
  const padLeft = 36;
  const padRight = 18;
  const padTop = 18;
  const padBottom = 34;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;

  const coords = validPoints.map((pt, idx) => {
    const x =
      validPoints.length === 1
        ? padLeft + chartW / 2
        : padLeft + (idx / (validPoints.length - 1)) * chartW;
    const pct = Math.max(0, Math.min(100, pt.percentage ?? 0));
    const y = padTop + chartH * (1 - pct / 100);
    return { ...pt, x, y, pct };
  });

  const polylinePoints = coords.map((c) => `${c.x},${c.y}`).join(' ');
  const areaPath =
    coords.length > 1
      ? `M ${coords[0].x} ${padTop + chartH} L ${coords.map((c) => `${c.x} ${c.y}`).join(' L ')} L ${coords[coords.length - 1].x} ${padTop + chartH} Z`
      : '';

  return (
    <div className="w-full">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-52 overflow-visible"
        role="img"
        aria-label="Average score trend chart"
      >
        {[0, 50, 100].map((val) => {
          const y = padTop + chartH * (1 - val / 100);
          return (
            <g key={val}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="#e4e4e7"
                strokeDasharray={val === 0 ? undefined : '3 3'}
              />
              <text
                x={padLeft - 6}
                y={y + 3}
                textAnchor="end"
                className="fill-zinc-400 text-[10px]"
              >
                {val}%
              </text>
            </g>
          );
        })}

        {areaPath && <path d={areaPath} fill="rgba(24, 24, 27, 0.06)" />}
        {coords.length > 1 && (
          <polyline
            fill="none"
            stroke="#18181b"
            strokeWidth="2.25"
            strokeLinejoin="round"
            strokeLinecap="round"
            points={polylinePoints}
          />
        )}

        {coords.map((pt, idx) => (
          <g key={`${pt.doc_id}-${idx}`}>
            <title>{`${pt.filename} (${pt.rubric_title}): ${pt.score}/${pt.max_score} (${pt.pct}%)`}</title>
            <circle cx={pt.x} cy={pt.y} r="4" className="fill-white stroke-zinc-900" strokeWidth="2" />
            <text
              x={pt.x}
              y={pt.y - 8}
              textAnchor="middle"
              className="fill-zinc-600 text-[10px] font-medium"
            >
              {pt.pct}%
            </text>
            <text
              x={pt.x}
              y={height - 12}
              textAnchor="middle"
              className="fill-zinc-500 text-[10px]"
            >
              #{idx + 1}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
