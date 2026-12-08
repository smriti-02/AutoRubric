'use client';

import { useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { createRubric, generateRubricWithAI } from '@/lib/api';
import { Criterion } from '@/lib/api/schemas';
import {
  Plus,
  Trash2,
  ChevronLeft,
  ArrowRight,
  Sparkles,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  SlidersHorizontal,
} from 'lucide-react';

type Mode = 'ai' | 'manual';

function roundScore(val: number): number {
  return Math.round((val + Number.EPSILON) * 100) / 100;
}

export default function NewRubricPage() {
  const router = useRouter();
  const queryClient = useQueryClient();

  const [mode, setMode] = useState<Mode>('ai');
  const [title, setTitle] = useState('');
  const [subject, setSubject] = useState('');
  const [question, setQuestion] = useState('');
  const [referenceAnswer, setReferenceAnswer] = useState('');
  const [totalMarks, setTotalMarks] = useState<number>(10);
  const [criteria, setCriteria] = useState<Criterion[]>([
    { id: 'c1', name: 'Criterion 1', description: '', expected_concepts: [], weight: 1.0, depends_on: [] },
  ]);

  const [hasGeneratedDraft, setHasGeneratedDraft] = useState(false);
  const [generationMeta, setGenerationMeta] = useState<{ provider: string; model: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const allocatedMarks = useMemo(
    () => roundScore(criteria.reduce((sum, c) => sum + (Number.isFinite(c.weight) ? c.weight : 0), 0)),
    [criteria]
  );

  const totalsMatch = useMemo(
    () => totalMarks > 0 && Math.abs(allocatedMarks - totalMarks) < 1e-4,
    [allocatedMarks, totalMarks]
  );

  const generateMutation = useMutation({
    mutationFn: generateRubricWithAI,
    onSuccess: (draft) => {
      setError(null);
      setTitle(draft.title);
      setSubject(draft.subject);
      setQuestion(draft.question);
      setReferenceAnswer(draft.reference_answer);
      setTotalMarks(draft.max_score);
      setCriteria(
        draft.criteria.map((c) => ({
          id: c.id,
          name: c.name || c.id,
          description: c.description,
          expected_concepts: c.expected_concepts || [],
          weight: c.weight,
          depends_on: c.depends_on || [],
        }))
      );
      setGenerationMeta({ provider: draft.provider, model: draft.model });
      setHasGeneratedDraft(true);
    },
    onError: (err: Error) => {
      setError(err.message || 'Failed to generate rubric with AI. Your inputs have been preserved.');
    },
  });

  const saveMutation = useMutation({
    mutationFn: createRubric,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['rubrics'] });
      queryClient.invalidateQueries({ queryKey: ['analyticsSummary'] });
      router.push(`/rubrics/${created.id}`);
    },
    onError: (err: Error) => {
      setError(err.message || 'Failed to save rubric');
    },
  });

  const hasCycle = (crit: Criterion[]) => {
    const adj = new Map<string, string[]>();
    crit.forEach((c) => adj.set(c.id, c.depends_on || []));

    const visited = new Set<string>();
    const recStack = new Set<string>();

    const dfs = (node: string): boolean => {
      if (!visited.has(node)) {
        visited.add(node);
        recStack.add(node);
        for (const neighbor of adj.get(node) || []) {
          if (!visited.has(neighbor) && dfs(neighbor)) return true;
          if (recStack.has(neighbor)) return true;
        }
      }
      recStack.delete(node);
      return false;
    };

    for (const node of adj.keys()) {
      if (dfs(node)) return true;
    }
    return false;
  };

  const validateForGeneration = (): string | null => {
    if (!title.trim()) return 'Assessment title is required for AI generation.';
    if (!subject.trim()) return 'Subject is required for AI generation.';
    if (!question.trim()) return 'Exam question is required for AI generation.';
    if (!referenceAnswer.trim()) return 'Ideal / reference answer is required for AI generation.';
    if (!Number.isFinite(totalMarks) || totalMarks <= 0) return 'Total marks must be greater than 0.';
    return null;
  };

  const handleGenerate = () => {
    setError(null);
    const valErr = validateForGeneration();
    if (valErr) {
      setError(valErr);
      return;
    }
    generateMutation.mutate({
      title: title.trim(),
      subject: subject.trim(),
      question: question.trim(),
      reference_answer: referenceAnswer.trim(),
      total_marks: Number(totalMarks),
    });
  };

  const validateForSave = (): string | null => {
    if (!title.trim()) return 'Assessment title is required.';
    if (!Number.isFinite(totalMarks) || totalMarks <= 0) return 'Total marks must be a positive number.';
    if (criteria.length === 0) return 'At least one criterion is required.';

    const ids = new Set<string>();
    for (const c of criteria) {
      const cid = c.id.trim();
      if (!cid) return 'Criterion ID cannot be empty.';
      if (ids.has(cid)) return `Duplicate criterion ID: ${cid}`;
      ids.add(cid);
      if (!c.description.trim()) return `Description is required for ${cid}.`;
      if (!Number.isFinite(c.weight) || c.weight <= 0) return `Weight must be positive for ${cid}.`;
    }

    for (const c of criteria) {
      for (const dep of c.depends_on || []) {
        if (dep === c.id.trim()) return `Criterion ${c.id} cannot depend on itself.`;
        if (!ids.has(dep)) return `Dependency ${dep} for ${c.id} does not exist.`;
      }
    }

    if (hasCycle(criteria)) {
      return 'Cycle detected in criterion dependencies.';
    }

    if (!totalsMatch) {
      return `Total allocated marks (${allocatedMarks}) must equal total marks (${totalMarks}) before saving.`;
    }

    return null;
  };

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const valErr = validateForSave();
    if (valErr) {
      setError(valErr);
      return;
    }
    saveMutation.mutate({
      title: title.trim(),
      ...(subject.trim() ? { subject: subject.trim() } : {}),
      ...(question.trim() ? { question: question.trim() } : {}),
      ...(referenceAnswer.trim() ? { reference_answer: referenceAnswer.trim() } : {}),
      max_score: Number(totalMarks),
      criteria: criteria.map((c) => ({
        id: c.id.trim(),
        ...(c.name?.trim() ? { name: c.name.trim() } : {}),
        description: c.description.trim(),
        ...(c.expected_concepts && c.expected_concepts.length > 0
          ? { expected_concepts: c.expected_concepts.filter(Boolean) }
          : {}),
        weight: roundScore(c.weight),
        depends_on: (c.depends_on || []).filter(Boolean),
      })),
    });
  };

  const addCriterion = () => {
    const existing = new Set(criteria.map((c) => c.id));
    let idx = criteria.length + 1;
    while (existing.has(`c${idx}`)) idx += 1;
    setCriteria([
      ...criteria,
      { id: `c${idx}`, name: `Criterion ${idx}`, description: '', expected_concepts: [], weight: 1.0, depends_on: [] },
    ]);
  };

  const removeCriterion = (index: number) => {
    const next = [...criteria];
    next.splice(index, 1);
    setCriteria(next);
  };

  const updateCriterion = (index: number, field: keyof Criterion, value: Criterion[keyof Criterion]) => {
    const next = [...criteria];
    next[index] = { ...next[index], [field]: value };
    setCriteria(next);
  };

  const showCriteriaEditor = mode === 'manual' || hasGeneratedDraft;

  return (
    <div className="max-w-4xl mx-auto space-y-6 min-w-0">
      <div className="flex items-center justify-between gap-4">
        <Link
          href="/rubrics"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-zinc-900 transition-colors"
        >
          <ChevronLeft className="w-3.5 h-3.5" />
          <span>Back to Manage Rubrics</span>
        </Link>
      </div>

      <div className="bg-white rounded-2xl border border-zinc-200/80 shadow-2xs p-6 sm:p-8 space-y-8">
        {/* Header & Mode Switcher */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-zinc-200/80">
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
              Rubric Specification
            </span>
            <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 mt-1">
              Create New Rubric
            </h1>
            <p className="text-xs text-zinc-500 mt-1">
              Draft criteria from an ideal answer using AI and review before saving, or build criteria manually.
            </p>
          </div>

          <div
            role="tablist"
            aria-label="Rubric creation mode"
            className="inline-flex p-1 rounded-xl bg-zinc-100 border border-zinc-200/80 self-start"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'ai'}
              onClick={() => {
                setMode('ai');
                setError(null);
              }}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium transition-colors ${
                mode === 'ai'
                  ? 'bg-zinc-900 text-white shadow-2xs'
                  : 'text-zinc-600 hover:text-zinc-900'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Generate with AI</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'manual'}
              onClick={() => {
                setMode('manual');
                setError(null);
              }}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium transition-colors ${
                mode === 'manual'
                  ? 'bg-zinc-900 text-white shadow-2xs'
                  : 'text-zinc-600 hover:text-zinc-900'
              }`}
            >
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>Manual Entry</span>
            </button>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium flex items-start gap-2.5"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-8" noValidate>
          {/* Assessment Context Inputs */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="sm:col-span-2">
              <label htmlFor="rubric-title" className="block text-xs font-medium text-zinc-700 mb-1.5">
                Assessment Title *
              </label>
              <input
                id="rubric-title"
                type="text"
                className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-zinc-200 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-900 outline-none"
                placeholder="e.g. Operating Systems Midterm — Processes & Threads"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
              />
            </div>

            <div>
              <label htmlFor="rubric-total-marks" className="block text-xs font-medium text-zinc-700 mb-1.5">
                Total Marks *
              </label>
              <input
                id="rubric-total-marks"
                type="number"
                step="0.5"
                min="0.5"
                className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-zinc-200 text-sm text-zinc-900 focus:border-zinc-900 outline-none"
                value={totalMarks}
                onChange={(e) => setTotalMarks(parseFloat(e.target.value) || 0)}
                required
              />
            </div>
          </div>

          <div>
            <label htmlFor="rubric-subject" className="block text-xs font-medium text-zinc-700 mb-1.5">
              Subject {mode === 'ai' ? '*' : <span className="text-zinc-400 font-normal">(Optional)</span>}
            </label>
            <input
              id="rubric-subject"
              type="text"
              className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-zinc-200 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-900 outline-none"
              placeholder="e.g. Operating Systems, Cellular Biology, Calculus"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="rubric-question" className="block text-xs font-medium text-zinc-700 mb-1.5">
              Question or Questions{' '}
              {mode === 'ai' ? '*' : <span className="text-zinc-400 font-normal">(Optional)</span>}
            </label>
            <textarea
              id="rubric-question"
              className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-zinc-200 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-900 outline-none h-24 resize-y"
              placeholder="e.g. Define processes and threads, compare them, and explain context switching."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="rubric-reference-answer" className="block text-xs font-medium text-zinc-700 mb-1.5">
              Ideal / Reference Answer{' '}
              {mode === 'ai' ? '*' : <span className="text-zinc-400 font-normal">(Optional)</span>}
            </label>
            <textarea
              id="rubric-reference-answer"
              className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-zinc-200 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-900 outline-none h-32 resize-y"
              placeholder="Provide the professor-approved ideal answer covering all concepts to be graded..."
              value={referenceAnswer}
              onChange={(e) => setReferenceAnswer(e.target.value)}
            />
          </div>

          {/* AI Generation Trigger */}
          {mode === 'ai' && (
            <div className="p-5 rounded-2xl bg-slate-50 border border-zinc-200/80 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-sm font-semibold text-zinc-900">
                  {hasGeneratedDraft ? 'AI Draft Ready for Review' : 'Generate Rubric Draft from Ideal Answer'}
                </h2>
                <p className="text-xs text-zinc-600 mt-0.5">
                  {hasGeneratedDraft && generationMeta
                    ? `Drafted via ${generationMeta.provider} (${generationMeta.model}). Review, edit criteria or weights below, then click Save Rubric.`
                    : 'Sends only your assessment prompt and ideal answer to generate an editable draft. Nothing is saved until you approve.'}
                </p>
              </div>
              <button
                type="button"
                onClick={handleGenerate}
                disabled={generateMutation.isPending}
                className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs sm:text-sm font-medium shadow-xs transition-colors disabled:opacity-50 shrink-0"
              >
                {hasGeneratedDraft ? <RefreshCw className="w-4 h-4" /> : <Sparkles className="w-4 h-4" />}
                <span>
                  {generateMutation.isPending
                    ? 'Generating Rubric...'
                    : hasGeneratedDraft
                      ? 'Regenerate Rubric'
                      : 'Generate Rubric with AI'}
                </span>
              </button>
            </div>
          )}

          {/* Criteria Review & Editing Section */}
          {showCriteriaEditor && (
            <div className="space-y-4 pt-2 border-t border-zinc-200/80">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-zinc-900">
                    {hasGeneratedDraft ? 'Preview & Edit Generated Criteria' : 'Assessment Criteria'}
                  </h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Adjust criterion descriptions, expected concepts, weights, or dependencies before saving.
                  </p>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  <div
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border ${
                      totalsMatch
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : 'bg-rose-50 text-rose-700 border-rose-200'
                    }`}
                  >
                    {totalsMatch ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                    ) : (
                      <AlertCircle className="w-3.5 h-3.5 text-rose-600" />
                    )}
                    <span>
                      Total allocated marks: {allocatedMarks} / {totalMarks}
                    </span>
                  </div>

                  {!totalsMatch && allocatedMarks > 0 && (
                    <button
                      type="button"
                      onClick={() => setTotalMarks(allocatedMarks)}
                      className="text-xs font-medium text-zinc-700 hover:text-zinc-900 px-2.5 py-1.5 rounded-lg border border-zinc-200 hover:bg-zinc-50"
                    >
                      Set Total = {allocatedMarks}
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={addCriterion}
                    className="inline-flex items-center gap-1 text-xs font-medium text-zinc-800 hover:text-black px-3 py-1.5 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 transition-colors"
                  >
                    <Plus size={14} />
                    <span>Add Criterion</span>
                  </button>
                </div>
              </div>

              <div className="space-y-4">
                {criteria.map((c, i) => (
                  <div
                    key={i}
                    className="p-5 rounded-2xl bg-zinc-50/70 border border-zinc-200/90 flex flex-col gap-4 relative"
                  >
                    {criteria.length > 1 && (
                      <button
                        type="button"
                        onClick={() => removeCriterion(i)}
                        className="absolute top-4 right-4 text-zinc-400 hover:text-rose-600 transition-colors p-1"
                        title="Remove criterion"
                        aria-label={`Remove criterion ${c.id}`}
                      >
                        <Trash2 size={16} />
                      </button>
                    )}

                    <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 mr-8">
                      <div>
                        <label className="block text-[11px] font-medium text-zinc-500 mb-1">
                          Criterion ID
                        </label>
                        <input
                          type="text"
                          aria-label={`Criterion ${i + 1} ID`}
                          className="w-full px-3 py-1.5 rounded-lg bg-white border border-zinc-200 text-xs text-zinc-900 font-mono focus:border-zinc-900 outline-none"
                          value={c.id}
                          onChange={(e) => updateCriterion(i, 'id', e.target.value)}
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="block text-[11px] font-medium text-zinc-500 mb-1">
                          Criterion Title
                        </label>
                        <input
                          type="text"
                          aria-label={`Criterion ${i + 1} Title`}
                          className="w-full px-3 py-1.5 rounded-lg bg-white border border-zinc-200 text-xs text-zinc-900 focus:border-zinc-900 outline-none"
                          placeholder="e.g. Process definition & characteristics"
                          value={c.name || ''}
                          onChange={(e) => updateCriterion(i, 'name', e.target.value)}
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-medium text-zinc-500 mb-1">
                          Marks / Weight
                        </label>
                        <input
                          type="number"
                          step="0.5"
                          min="0.1"
                          aria-label={`Criterion ${i + 1} Weight`}
                          className="w-full px-3 py-1.5 rounded-lg bg-white border border-zinc-200 text-xs text-zinc-900 focus:border-zinc-900 outline-none"
                          value={c.weight}
                          onChange={(e) => updateCriterion(i, 'weight', parseFloat(e.target.value) || 0)}
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-[11px] font-medium text-zinc-500 mb-1">
                        Description &amp; Grading Guidance
                      </label>
                      <textarea
                        aria-label={`Criterion ${i + 1} Description`}
                        className="w-full px-3 py-2 rounded-lg bg-white border border-zinc-200 text-xs text-zinc-900 focus:border-zinc-900 outline-none h-16 resize-y"
                        placeholder="Specify what concept or explanation earns credit..."
                        value={c.description}
                        onChange={(e) => updateCriterion(i, 'description', e.target.value)}
                      />
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-[11px] font-medium text-zinc-500 mb-1">
                          Expected Concepts (comma separated, optional)
                        </label>
                        <input
                          type="text"
                          aria-label={`Criterion ${i + 1} Expected Concepts`}
                          className="w-full px-3 py-1.5 rounded-lg bg-white border border-zinc-200 text-xs text-zinc-900 focus:border-zinc-900 outline-none"
                          placeholder="e.g. isolated address space, PCB, heavy context switch"
                          value={(c.expected_concepts || []).join(', ')}
                          onChange={(e) =>
                            updateCriterion(
                              i,
                              'expected_concepts',
                              e.target.value.split(',').map((s) => s.trim()).filter(Boolean)
                            )
                          }
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-medium text-zinc-500 mb-1">
                          Depends On (comma separated IDs)
                        </label>
                        <input
                          type="text"
                          aria-label={`Criterion ${i + 1} Depends On`}
                          className="w-full px-3 py-1.5 rounded-lg bg-white border border-zinc-200 text-xs text-zinc-900 font-mono focus:border-zinc-900 outline-none"
                          placeholder="e.g. c1, c2"
                          value={(c.depends_on || []).join(', ')}
                          onChange={(e) =>
                            updateCriterion(
                              i,
                              'depends_on',
                              e.target.value.split(',').map((s) => s.trim()).filter(Boolean)
                            )
                          }
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <div className="pt-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <p className="text-xs text-zinc-500">
                  {totalsMatch
                    ? `Ready to save (${allocatedMarks} / ${totalMarks} marks allocated).`
                    : `Adjust criterion weights or total marks so allocated marks (${allocatedMarks}) equal ${totalMarks}.`}
                </p>
                <button
                  type="submit"
                  disabled={saveMutation.isPending || !totalsMatch}
                  className="inline-flex items-center justify-center gap-2 py-3 px-6 rounded-xl bg-zinc-900 hover:bg-black text-white text-sm font-medium tracking-tight shadow-sm transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <span>{saveMutation.isPending ? 'Saving...' : 'Save Rubric'}</span>
                  {!saveMutation.isPending && <ArrowRight className="w-4 h-4 stroke-[2]" />}
                </button>
              </div>
            </div>
          )}
        </form>
      </div>
    </div>
  );
}
