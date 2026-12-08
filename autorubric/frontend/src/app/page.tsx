'use client';

import Link from "next/link";
import { useSyncExternalStore } from "react";
import { useAuth } from "@/hooks/useAuth";
import {
  ShieldCheck,
  ArrowRight,
  BookOpen,
  UploadCloud,
  CheckCircle2,
  ListChecks,
  Cpu,
  Layers,
  FileSearch,
  MessageSquareText,
  ShieldAlert,
} from "lucide-react";

const HOW_IT_WORKS_STEPS = [
  {
    step: "01",
    title: "Create or select a grading rubric.",
    description:
      "Define evaluation criteria, point weights, prerequisite dependencies, and optional reference answers tailored to your course.",
    icon: BookOpen,
  },
  {
    step: "02",
    title: "Upload a student's answer PDF.",
    description:
      "Submit an individual assignment or cohort batch. AutoRubric extracts visible propositions and runs structural security checks.",
    icon: UploadCloud,
  },
  {
    step: "03",
    title: "Receive criterion-wise marks, evidence and feedback.",
    description:
      "Inspect per-criterion classifications, extracted supporting quotes, weighted scores, and highlighted PDF annotations.",
    icon: CheckCircle2,
  },
];

const FEATURES = [
  {
    title: "Rubric-based evaluation",
    description:
      "Compile structured rubrics with explicit point allocations and prerequisite criterion dependencies before any script is graded.",
    icon: ListChecks,
  },
  {
    title: "AI-assisted answer assessment",
    description:
      "Match student answer segments to relevant rubric criteria and evaluate semantic coverage across descriptive responses.",
    icon: Cpu,
  },
  {
    title: "Criterion-wise scoring",
    description:
      "Compute marks deterministically per criterion from four credit states (Full Credit, Partial Credit, Misconception, No Credit).",
    icon: Layers,
  },
  {
    title: "Evidence-backed grading",
    description:
      "Tie each grading decision directly to supporting student propositions and bounding-box regions inside the submitted PDF.",
    icon: FileSearch,
  },
  {
    title: "Transparent grading feedback",
    description:
      "Surface clear evaluator provenance, per-criterion explanations, and cryptographic score verification against stored audit bundles.",
    icon: MessageSquareText,
  },
  {
    title: "Review flags for uncertain cases",
    description:
      "Automatically quarantine hidden text, prompt-injection attempts, low-similarity matches, or conflicting criteria for instructor review.",
    icon: ShieldAlert,
  },
];

export default function LandingPage() {
  const { token } = useAuth();
  const isClient = useSyncExternalStore(() => () => {}, () => true, () => false);
  const isAuthenticated = isClient && Boolean(token);
  const primaryHref = isAuthenticated ? "/dashboard" : "/login";

  return (
    <div className="min-h-screen flex flex-col bg-white text-zinc-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 bg-white/85 backdrop-blur border-b border-zinc-200/80">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 font-semibold text-base tracking-tight text-zinc-900">
            <div className="w-8 h-8 rounded-xl bg-zinc-900 text-white flex items-center justify-center shadow-sm">
              <ShieldCheck className="w-4 h-4 stroke-[2]" />
            </div>
            <span>AutoRubric</span>
          </Link>

          <nav className="hidden sm:flex items-center gap-6 text-sm font-medium text-zinc-600">
            <a href="#how-it-works" className="hover:text-zinc-900 transition-colors">
              How It Works
            </a>
            <a href="#features" className="hover:text-zinc-900 transition-colors">
              Features
            </a>
          </nav>

          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs sm:text-sm font-medium transition-colors shadow-sm"
              >
                <span>Open Dashboard</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="text-xs sm:text-sm font-medium text-zinc-600 hover:text-zinc-900 px-3 py-2 transition-colors"
                >
                  Sign In
                </Link>
                <Link
                  href="/login"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-zinc-900 hover:bg-black text-white text-xs sm:text-sm font-medium transition-colors shadow-sm"
                >
                  <span>Get Started</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-zinc-200/70 bg-gradient-to-b from-slate-50/90 via-white to-white">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-20 sm:py-28">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-zinc-100 border border-zinc-200 text-xs font-medium text-zinc-700 mb-6">
              <span>AutoRubric</span>
              <span className="text-zinc-300">•</span>
              <span>AI-Powered Academic Assessment Platform</span>
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-[3.5rem] font-semibold tracking-tight text-zinc-950 leading-[1.1]">
              Smarter Assessment. Consistent Evaluation.
            </h1>

            <p className="mt-6 text-base sm:text-lg text-zinc-600 leading-relaxed max-w-2xl">
              AutoRubric helps professors grade descriptive student answers using structured rubrics,
              AI-assisted semantic matching, deterministic weighted scoring, and verifiable PDF
              evidence annotations.
            </p>

            <div className="mt-9 flex flex-wrap items-center gap-3.5">
              <Link
                href={primaryHref}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-zinc-900 hover:bg-black text-white text-sm font-medium shadow-sm transition-colors"
              >
                <span>Get Started</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-white hover:bg-zinc-50 text-zinc-800 border border-zinc-300 text-sm font-medium transition-colors"
              >
                <span>How It Works</span>
              </a>
            </div>
          </div>

          {/* Grounded Workflow Summary Strip */}
          <div className="mt-14 grid grid-cols-1 sm:grid-cols-3 gap-4 pt-8 border-t border-zinc-200/70">
            <div className="p-4 rounded-xl bg-white border border-zinc-200/80 shadow-xs">
              <div className="text-xs font-semibold uppercase tracking-wider text-zinc-400">Rubric DAG</div>
              <div className="mt-1 text-sm font-semibold text-zinc-900">Criterion-by-Criterion Control</div>
              <p className="mt-1 text-xs text-zinc-500">
                Explicit point weights and prerequisite rules keep scoring aligned with instructor intent.
              </p>
            </div>
            <div className="p-4 rounded-xl bg-white border border-zinc-200/80 shadow-xs">
              <div className="text-xs font-semibold uppercase tracking-wider text-zinc-400">Auditability</div>
              <div className="mt-1 text-sm font-semibold text-zinc-900">Evidence Quotes &amp; PDF Boxes</div>
              <p className="mt-1 text-xs text-zinc-500">
                Every criterion grade links back to extracted response propositions and PDF coordinates.
              </p>
            </div>
            <div className="p-4 rounded-xl bg-white border border-zinc-200/80 shadow-xs">
              <div className="text-xs font-semibold uppercase tracking-wider text-zinc-400">Safety Layer</div>
              <div className="mt-1 text-sm font-semibold text-zinc-900">Fail-Closed Review Flags</div>
              <p className="mt-1 text-xs text-zinc-500">
                Suspicious formatting, hidden text, or uncertain matches trigger manual instructor review.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-20 bg-[#f8f9fb] border-b border-zinc-200/70">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="max-w-2xl">
            <span className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              How It Works
            </span>
            <h2 className="mt-2 text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
              From rubric design to verified student feedback in three steps
            </h2>
          </div>

          <div className="mt-10 grid grid-cols-1 md:grid-cols-3 gap-6">
            {HOW_IT_WORKS_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.step}
                  className="bg-white rounded-2xl border border-zinc-200/90 p-6 shadow-xs flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between mb-5">
                      <div className="w-10 h-10 rounded-xl bg-zinc-900 text-white flex items-center justify-center">
                        <Icon className="w-5 h-5" />
                      </div>
                      <span className="text-xs font-semibold tracking-wider text-zinc-400">
                        STEP {item.step}
                      </span>
                    </div>
                    <h3 className="text-base font-semibold text-zinc-900 leading-snug">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm text-zinc-600 leading-relaxed">
                      {item.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="py-20 bg-white border-b border-zinc-200/70">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="max-w-2xl">
            <span className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Platform Capabilities
            </span>
            <h2 className="mt-2 text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
              Built for transparent, repeatable academic grading
            </h2>
            <p className="mt-2 text-sm text-zinc-600">
              Designed to assist instructors with structured grading workflows while keeping human oversight in command.
            </p>
          </div>

          <div className="mt-10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <div
                  key={feat.title}
                  className="rounded-2xl border border-zinc-200/90 p-6 bg-white hover:border-zinc-300 transition-colors"
                >
                  <div className="w-9 h-9 rounded-lg bg-zinc-100 text-zinc-800 flex items-center justify-center mb-4">
                    <Icon className="w-4 h-4" />
                  </div>
                  <h3 className="text-sm font-semibold text-zinc-900">{feat.title}</h3>
                  <p className="mt-1.5 text-sm text-zinc-600 leading-relaxed">{feat.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="py-16 sm:py-20 bg-slate-50">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 text-center">
          <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-900">
            Ready to bring structured consistency to your paper grading?
          </h2>
          <p className="mt-3 text-sm sm:text-base text-zinc-600 max-w-xl mx-auto">
            Create your first assessment rubric, upload student PDF responses, and review
            criterion-wise marks with verifiable evidence.
          </p>
          <div className="mt-7 flex justify-center gap-3">
            <Link
              href={primaryHref}
              className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-zinc-900 hover:bg-black text-white text-sm font-medium shadow-sm transition-colors"
            >
              <span>{isAuthenticated ? "Go to Dashboard" : "Get Started"}</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 bg-white border-t border-zinc-200/80">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-zinc-500">
          <div className="flex items-center gap-2 font-medium text-zinc-700">
            <ShieldCheck className="w-4 h-4 text-zinc-900" />
            <span>AutoRubric</span>
          </div>
          <p>AI-assisted academic rubric assessment and evidence verification.</p>
        </div>
      </footer>
    </div>
  );
}
