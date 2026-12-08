import { z } from "zod";

export const UserSchema = z.object({
  id: z.string(),
  email: z.string(),
  full_name: z.string().nullable().optional(),
  role: z.string()
});
export type User = z.infer<typeof UserSchema>;

export const LoginResponseSchema = z.object({
  access_token: z.string(),
  token_type: z.string(),
  user: UserSchema
});
export type LoginResponse = z.infer<typeof LoginResponseSchema>;

export const CriterionSchema = z.object({
  id: z.string().min(1, "ID is required"),
  description: z.string().min(1, "Description is required"),
  weight: z.number().positive("Weight must be positive"),
  depends_on: z.array(z.string()),
});
export type Criterion = z.infer<typeof CriterionSchema>;

export const RubricSchema = z.object({
  id: z.string(),
  title: z.string().min(1, "Title is required"),
  question: z.string().optional(),
  reference_answer: z.string().optional(),
  max_score: z.number().optional(),
  created_at: z.string().optional(),
  criteria: z.array(CriterionSchema),
});
export type Rubric = z.infer<typeof RubricSchema>;

export const CreateRubricRequestSchema = z.object({
  title: z.string().min(1, "Title is required"),
  question: z.string().optional(),
  reference_answer: z.string().optional(),
  criteria: z.array(CriterionSchema),
});
export type CreateRubricRequest = z.infer<typeof CreateRubricRequestSchema>;

export const JobSchema = z.object({
  job_id: z.string(),
  status: z.string(),
  error: z.string().nullable(),
  doc_id: z.string().optional(),
  created_at: z.string(),
  updated_at: z.string(),
  events: z.array(z.unknown()),
});
export type Job = z.infer<typeof JobSchema>;

export interface EvaluationHistoryItem {
  doc_id: string;
  job_id: string | null;
  filename: string;
  rubric_id: string;
  rubric_title: string;
  cohort_id?: string | null;
  status: string;
  error?: string | null;
  total_marks: number | null;
  max_marks: number | null;
  percentage: number | null;
  needs_review: boolean;
  created_at: string | null;
}

export interface GradeDistribution {
  FULL_CREDIT: number;
  PARTIAL_CREDIT: number;
  MISCONCEPTION: number;
  NO_CREDIT: number;
}

export interface EvaluationTimePoint {
  date: string;
  count: number;
  average_score: number | null;
}

export interface ScoreTrendPoint {
  doc_id: string;
  filename: string;
  rubric_title: string;
  date: string | null;
  score: number | null;
  max_score: number | null;
  percentage: number | null;
}

export interface RecentRubricItem {
  id: string;
  title: string;
  criteria_count: number;
  max_score: number;
  created_at: string | null;
}

export interface RubricBreakdownItem {
  rubric_id: string;
  rubric_title: string;
  criteria_count: number;
  max_score: number;
  evaluation_count: number;
  average_score: number | null;
  needs_review_count: number;
}

export interface AnalyticsSummary {
  total_evaluated: number;
  total_submissions: number;
  average_score: number | null;
  average_marks: number | null;
  total_rubrics: number;
  needs_review: number;
  grade_distribution: GradeDistribution;
  evaluations_over_time: EvaluationTimePoint[];
  average_score_trend: ScoreTrendPoint[];
  recent_evaluations: EvaluationHistoryItem[];
  recent_rubrics: RecentRubricItem[];
  rubric_breakdown: RubricBreakdownItem[];
}
