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
  name: z.string().optional(),
  description: z.string().min(1, "Description is required"),
  expected_concepts: z.array(z.string()).optional(),
  weight: z.number().positive("Weight must be positive"),
  depends_on: z.array(z.string()),
});
export type Criterion = z.infer<typeof CriterionSchema>;

export const RubricSchema = z.object({
  id: z.string(),
  title: z.string().min(1, "Title is required"),
  subject: z.string().optional(),
  question: z.string().optional(),
  reference_answer: z.string().optional(),
  max_score: z.number().optional(),
  created_at: z.string().optional(),
  is_valid: z.boolean().optional(),
  validation_error: z.string().optional(),
  criteria: z.array(CriterionSchema),
});
export type Rubric = z.infer<typeof RubricSchema>;

export const CreateRubricRequestSchema = z.object({
  title: z.string().min(1, "Title is required"),
  subject: z.string().optional(),
  question: z.string().optional(),
  reference_answer: z.string().optional(),
  max_score: z.number().positive().optional(),
  criteria: z.array(CriterionSchema).min(1, "At least one criterion is required"),
});
export type CreateRubricRequest = z.infer<typeof CreateRubricRequestSchema>;

export interface GenerateRubricRequest {
  title: string;
  subject: string;
  question: string;
  reference_answer: string;
  total_marks: number;
}

export interface GeneratedCriterion {
  id: string;
  name?: string;
  description: string;
  expected_concepts?: string[];
  weight: number;
  depends_on: string[];
}

export interface GenerateRubricResponse {
  title: string;
  subject: string;
  question: string;
  reference_answer: string;
  max_score: number;
  provider: string;
  model: string;
  criteria: GeneratedCriterion[];
}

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
  is_valid?: boolean;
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
  average_max_marks?: number | null;
  total_awarded_marks?: number;
  total_max_marks?: number;
  total_rubrics: number;
  invalid_rubrics_count?: number;
  needs_review: number;
  total_classifications?: number;
  grade_distribution: GradeDistribution;
  evaluations_over_time: EvaluationTimePoint[];
  average_score_trend: ScoreTrendPoint[];
  recent_evaluations: EvaluationHistoryItem[];
  recent_rubrics: RecentRubricItem[];
  rubric_breakdown: RubricBreakdownItem[];
}
