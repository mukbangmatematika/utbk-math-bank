export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "/api";

export interface AuthUser {
  id: string;
  username: string;
  full_name: string;
  role: "admin" | "tutor";
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface AuthStatusResponse {
  auth_enabled: boolean;
  needs_setup: boolean;
  user: AuthUser | null;
}

export interface DriveStatus {
  enabled: boolean;
  client_secrets_present: boolean;
  token_present: boolean;
  authenticated: boolean;
  account_email: string | null;
  status_label: string;
  message: string;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  database_dialect: string;
  database_connected: boolean;
  gemini_api_configured: boolean;
  google_drive: DriveStatus;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

export interface SourceFile {
  id: string;
  document_id: string;
  original_filename: string;
  stored_filename: string;
  file_role: string;
  page_number: number;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  storage_backend: string;
  gdrive_file_id: string | null;
  gdrive_web_link: string | null;
  extraction_status: string;
  ocr_error: string | null;
  created_at: string;
}

export interface SourceDocument {
  id: string;
  title: string;
  year: number | null;
  category_id: string | null;
  source_type: string;
  upload_status: string;
  total_pages: number;
  notes: string | null;
  gdrive_folder_id: string | null;
  created_at: string;
  updated_at: string;
  files: SourceFile[];
}

export interface DashboardSummary {
  total_original_questions: number;
  total_approved_questions: number;
  pending_reviews: number;
  needs_correction: number;
  total_modified_questions: number;
  total_source_documents: number;
  total_source_pages_pending_ocr: number;
  questions_by_section: { category_id: string; category_name: string; count: number }[];
  questions_by_year: { year: number | null; count: number }[];
  recent_uploads: {
    id: string;
    title: string;
    source_type: string;
    total_pages: number;
    upload_status: string;
    year: number | null;
    created_at: string;
  }[];
  recent_exports: {
    id: string;
    title: string;
    module_type: string;
    compile_status: string;
    created_at: string;
  }[];
}

export interface OCREstimateResponse {
  mode: string;
  model_name: string;
  total_files: number;
  total_units: number;
  cached_units: number;
  uncached_units: number;
  estimated_input_tokens: number;
  estimated_output_tokens: number;
  estimated_cost_usd: number;
  current_monthly_spend_usd: number;
  monthly_budget_usd: number;
  within_budget: boolean;
}

export interface OCRJob {
  id: string;
  document_id: string | null;
  mode: string;
  model_name: string;
  status: string;
  total_units: number;
  processed_units: number;
  extracted_questions_count: number;
  estimated_cost_usd: number;
  actual_cost_usd: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface AIUsageLogItem {
  id: string;
  task_type: string;
  provider: string;
  model_name: string;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface UsageBreakdownItem {
  label: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number;
}

export interface AIUsageSummary {
  gemini_api_configured: boolean;
  ocr_model: string;
  reasoning_model: string;
  monthly_budget_usd: number;
  current_monthly_spend_usd: number;
  budget_utilization_pct: number;
  total_input_tokens: number;
  total_output_tokens: number;
  quota_exceeded_count: number;
  error_count: number;
  by_task: UsageBreakdownItem[];
  by_model: UsageBreakdownItem[];
  recent_logs: AIUsageLogItem[];
}

export interface BackupItem {
  filename: string;
  size_bytes: number;
  created_at: string;
  label: string | null;
  include_files: boolean;
  file_count: number;
  table_counts: Record<string, number>;
  valid: boolean;
  gdrive_file_id?: string | null;
  gdrive_message?: string;
}

export interface RestoreResult {
  source_backup: string;
  restored_counts: Record<string, number>;
  files_restored: number;
  safety_backup: string | null;
}

export interface IntegrityReport {
  status: string;
  checked_source_files: number;
  missing_source_files_count: number;
  checked_question_images: number;
  missing_question_images_count: number;
  original_questions_without_source_scan: number;
  modified_questions_without_provenance: number;
}

export interface SystemLogsResponse {
  log_file: string;
  lines: string[];
}

export interface ExtractedPreviewItem {
  id: string;
  question_code: string;
  question_number: string | null;
  question_latex: string;
  options_json: Record<string, string>;
  topic: string | null;
  difficulty: string;
  status: string;
  has_diagram: boolean;
  ocr_model_used: string | null;
  ocr_confidence: number | null;
  diagram_count: number;
  created_at: string;
}

export interface QuestionImageItem {
  id: string;
  question_id: string;
  source_file_id: string | null;
  image_role: string;
  figure_label: string | null;
  sort_order: number;
  created_at: string;
}

export interface QuestionVersionItem {
  id: string;
  version_number: number;
  snapshot_json: Record<string, unknown>;
  change_note: string | null;
  created_at: string;
}

export interface ReviewQuestion {
  id: string;
  question_code: string;
  source_document_id: string | null;
  category_id: string | null;
  year: number | null;
  subject: string;
  topic: string | null;
  subtopic: string | null;
  question_number: string | null;
  question_type: string;
  question_latex: string;
  options_json: Record<string, string> | null;
  correct_answer: string | null;
  solution_latex: string | null;
  difficulty: "easy" | "medium" | "hard" | "hots";
  status: "pending_review" | "approved" | "needs_correction" | "archived";
  tags_json: string[] | null;
  has_diagram: boolean;
  ocr_confidence: number | null;
  ocr_model_used: string | null;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  images: QuestionImageItem[];
  versions: QuestionVersionItem[];
}

export interface ReviewQueueResponse {
  counts: {
    pending_review: number;
    needs_correction: number;
    approved: number;
    all: number;
  };
  items: ReviewQuestion[];
}

export interface ReviewDraftUpdatePayload {
  category_id?: string | null;
  year?: number | null;
  topic?: string | null;
  subtopic?: string | null;
  question_number?: string | null;
  question_type?: string;
  question_latex?: string;
  options_json?: Record<string, string>;
  correct_answer?: string | null;
  solution_latex?: string | null;
  difficulty?: "easy" | "medium" | "hard" | "hots";
  tags_json?: string[];
  change_note?: string;
}

export interface LibraryListResponse {
  total: number;
  available_years: number[];
  available_topics: string[];
  available_subtopics: string[];
  items: ReviewQuestion[];
}

export interface ParsedTexQuestion {
  question_number: string | null;
  question_latex: string;
  options: Record<string, string>;
  correct_answer: string | null;
  solution_latex: string | null;
  question_type: string;
}

export interface DuplicateMatch {
  question_a: {
    id: string;
    question_code: string;
    year: number | null;
    topic: string | null;
    question_latex: string;
  };
  question_b: {
    id: string;
    question_code: string;
    year: number | null;
    topic: string | null;
    question_latex: string;
  };
  similarity: number;
  match_type: string;
}

export interface DuplicateReportResponse {
  total_checked: number;
  matches_count: number;
  matches: DuplicateMatch[];
}

export interface LibraryLatexExportResponse {
  filename: string;
  question_count: number;
  latex_source: string;
}

export interface ReferenceExample {
  id: string;
  question_code: string;
  year: number | null;
  topic: string | null;
  difficulty: string;
  question_latex: string;
  relevance_score: number;
}

export interface RetrievalBundleResponse {
  references: ReferenceExample[];
  system_prompt: string;
  user_prompt: string;
}

export interface ModifiedReferenceLink {
  original_question_id: string;
  original_question_code: string | null;
  original_year: number | null;
  original_topic: string | null;
  similarity_score: number | null;
}

export interface ModifiedQuestion {
  id: string;
  question_code: string;
  category_id: string | null;
  subject: string;
  topic: string | null;
  subtopic: string | null;
  question_type: string;
  difficulty: "easy" | "medium" | "hard" | "hots";
  question_latex: string;
  options_json: Record<string, string> | null;
  correct_answer: string | null;
  solution_latex: string | null;
  verification_status: "verified" | "flagged_uncertain" | "unverified";
  verification_notes: string | null;
  status: "pending_review" | "approved" | "rejected" | "archived";
  generation_params_json: Record<string, unknown> | null;
  model_used: string | null;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  reference_links: ModifiedReferenceLink[];
}

export interface CompilerStatus {
  available: boolean;
  compiler_name: string | null;
  compiler_path: string | null;
}

export interface ExportDocumentItem {
  id: string;
  question_source: "original" | "modified";
  question_id: string;
  sort_order: number;
  custom_number: string | null;
}

export interface ExportDocument {
  id: string;
  title: string;
  module_type: string;
  output_mode: string;
  config_json: Record<string, unknown> | null;
  tex_local_path: string | null;
  pdf_local_path: string | null;
  tex_gdrive_file_id: string | null;
  pdf_gdrive_file_id: string | null;
  compile_status: string;
  created_at: string;
  items: ExportDocumentItem[];
  has_tex: boolean;
  has_pdf: boolean;
  compile_log: string | null;
}

export type TrashItemType = "document" | "original_question" | "modified_question" | "export";

export interface TrashItemDocument {
  id: string;
  title: string;
  source_type: string;
  total_pages: number;
  year: number | null;
  deleted_at: string | null;
}

export interface TrashItemQuestion {
  id: string;
  question_code: string;
  question_number?: string | null;
  topic: string | null;
  subtopic: string | null;
  year?: number | null;
  status: string;
  question_latex: string;
  deleted_at: string | null;
}

export interface TrashItemExport {
  id: string;
  title: string;
  module_type: string;
  output_mode: string;
  compile_status: string;
  deleted_at: string | null;
}

export interface TrashListResponse {
  counts: {
    documents: number;
    original_questions: number;
    modified_questions: number;
    exports: number;
    total: number;
  };
  documents: TrashItemDocument[];
  original_questions: TrashItemQuestion[];
  modified_questions: TrashItemQuestion[];
  exports: TrashItemExport[];
}

export type SuggestionStatus = "process" | "done" | "denied";
export type SuggestionCategory = "ui_ux" | "feature" | "bug" | "content" | "other";
export type SuggestionPriority = "low" | "medium" | "high";

export interface SuggestionItem {
  id: string;
  title: string;
  description: string;
  category: SuggestionCategory | string;
  priority: SuggestionPriority | string;
  status: SuggestionStatus;
  admin_note: string | null;
  author_user_id: string | null;
  author_name: string;
  author_username: string | null;
  created_at: string;
  updated_at: string;
}

export interface SuggestionListResponse {
  counts: {
    all: number;
    process: number;
    done: number;
    denied: number;
  };
  items: SuggestionItem[];
}

export interface ActivityLogItem {
  id: string;
  actor_user_id: string | null;
  actor_name: string;
  actor_username: string | null;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  summary: string;
  created_at: string;
}

export type MaterialType = "theorem" | "formula" | "concept" | "worked_example" | "notes" | "table";

export interface MaterialBlockItem {
  id: string;
  material_code: string;
  category_id: string | null;
  year: number | null;
  topic: string | null;
  subtopic: string | null;
  title: string | null;
  material_type: MaterialType | string;
  content_latex: string;
  has_tikz: boolean;
  has_image: boolean;
  asset_files_json: string[] | null;
  source_file_name: string | null;
  tags_json: string[] | null;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface MaterialListResponse {
  total: number;
  available_topics: string[];
  available_subtopics: string[];
  items: MaterialBlockItem[];
}

export interface ParsedMaterialCandidate {
  temp_id: string;
  topic: string | null;
  subtopic: string | null;
  title: string | null;
  material_type: MaterialType | string;
  content_latex: string;
  has_tikz: boolean;
  image_refs: string[];
}

export interface ParsedQuestionCandidate {
  temp_id: string;
  topic: string | null;
  subtopic: string | null;
  question_number: string | null;
  question_type: string;
  question_latex: string;
  options: Record<string, string>;
  correct_answer: string | null;
  solution_latex: string | null;
  has_tikz: boolean;
  image_refs: string[];
}

export interface SmartParseResponse {
  source_filename: string;
  found_image_refs: string[];
  resolved_assets: Record<string, string>;
  missing_image_refs: string[];
  materials: ParsedMaterialCandidate[];
  questions: ParsedQuestionCandidate[];
}

export interface SmartCommitResponse {
  materials_created: number;
  questions_created: number;
  material_ids: string[];
  question_ids: string[];
}

export interface StagedLatexBundle {
  bundle_id: string;
  title: string;
  filename: string;
  tex_files: string[];
  image_files: string[];
  total_size_bytes: number;
  gdrive_file_id: string | null;
  category_id: string | null;
  category_name: string | null;
  year: number | null;
  topics: string[];
  subtopic: string | null;
  difficulty: string;
  question_status: string;
  status: "pending_antigravity" | "imported" | string;
  imported_materials_count: number;
  imported_questions_count: number;
  created_by: string | null;
  created_at: string;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    cache: "no-store",
  });
  if (!res.ok) {
    if (
      res.status === 401 &&
      typeof window !== "undefined" &&
      window.location.pathname !== "/login" &&
      !path.startsWith("/auth/")
    ) {
      window.location.href = "/login";
    }
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore non-JSON errors
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getAuthStatus: () => requestJson<AuthStatusResponse>("/auth/status"),
  setupInitialAdmin: (payload: { username: string; full_name: string; password: string }) =>
    requestJson<{ access_token: string; user: AuthUser }>("/auth/setup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  login: (payload: { username: string; password: string }) =>
    requestJson<{ access_token: string; user: AuthUser }>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  logout: () => requestJson<{ logged_out: boolean }>("/auth/logout", { method: "POST" }),
  listUsers: () => requestJson<AuthUser[]>("/auth/users"),
  createUser: (payload: {
    username: string;
    full_name: string;
    password: string;
    role: "admin" | "tutor";
  }) =>
    requestJson<AuthUser>("/auth/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateUser: (
    id: string,
    payload: {
      full_name?: string;
      role?: "admin" | "tutor";
      is_active?: boolean;
      password?: string;
    }
  ) =>
    requestJson<AuthUser>(`/auth/users/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteUser: (id: string) => requestJson<void>(`/auth/users/${id}`, { method: "DELETE" }),
  getHealth: () => requestJson<HealthResponse>("/health"),
  getDashboardSummary: () => requestJson<DashboardSummary>("/dashboard/summary"),
  listCategories: (includeInactive = false) =>
    requestJson<Category[]>(`/categories?include_inactive=${includeInactive}`),
  createCategory: (payload: { name: string; description?: string; sort_order?: number }) =>
    requestJson<Category>("/categories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateCategory: (
    id: string,
    payload: { name?: string; description?: string; is_active?: boolean; sort_order?: number }
  ) =>
    requestJson<Category>(`/categories/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listUploads: () => requestJson<SourceDocument[]>("/uploads"),
  uploadSources: (formData: FormData) =>
    requestJson<SourceDocument>("/uploads", {
      method: "POST",
      body: formData,
    }),
  updateUpload: (
    id: string,
    payload: {
      title?: string;
      year?: number | null;
      category_id?: string | null;
      notes?: string | null;
      sync_to_questions?: boolean;
    }
  ) =>
    requestJson<SourceDocument>(`/uploads/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteUpload: (id: string, opts?: { force?: boolean; deleteQuestions?: boolean }) => {
    const qs = new URLSearchParams();
    if (opts?.force) qs.set("force", "true");
    if (opts?.deleteQuestions) qs.set("delete_questions", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<void>(`/uploads/${id}${suffix}`, {
      method: "DELETE",
    });
  },
  getGDriveAuthUrl: () => requestJson<{ auth_url: string; state: string }>("/storage/gdrive/auth-url"),
  disconnectGDrive: () =>
    requestJson<{ disconnected: boolean }>("/storage/gdrive/disconnect", { method: "POST" }),
  syncDocumentToDrive: (docId: string) =>
    requestJson<{ synced_files: number }>(`/storage/gdrive/sync-document/${docId}`, {
      method: "POST",
    }),
  syncAllToDrive: () =>
    requestJson<{
      synced_source_files: number;
      synced_diagrams: number;
      synced_exports: number;
      total_synced: number;
    }>("/storage/gdrive/sync-all", { method: "POST" }),
  getSourceFileImageUrl: (fileId: string, thumbnail = true) =>
    `${API_BASE_URL}/uploads/files/${fileId}/image?thumbnail=${thumbnail}`,
  estimateOcr: (payload: {
    file_ids: string[];
    mode: "per_page" | "multi_image_single_question";
    model_tier: "economical" | "high_accuracy";
  }) =>
    requestJson<OCREstimateResponse>("/ocr/estimate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  runOcr: (payload: {
    file_ids: string[];
    mode: "per_page" | "multi_image_single_question";
    model_tier: "economical" | "high_accuracy";
    bypass_cache?: boolean;
  }) =>
    requestJson<OCRJob>("/ocr/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listOcrJobs: () => requestJson<OCRJob[]>("/ocr/jobs"),
  listExtractedPreview: () => requestJson<ExtractedPreviewItem[]>("/ocr/extracted-preview"),
  getAiUsage: () => requestJson<AIUsageSummary>("/ai/usage"),
  updateAiSettings: (payload: {
    ocr_model?: string;
    reasoning_model?: string;
    monthly_budget_usd?: number;
  }) =>
    requestJson<AIUsageSummary>("/ai/settings", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getReviewQueue: (status = "pending_review") =>
    requestJson<ReviewQueueResponse>(`/reviews/queue?status=${encodeURIComponent(status)}`),
  getReviewImageUrl: (imageId: string) => `${API_BASE_URL}/reviews/images/${imageId}`,
  saveReviewDraft: (questionId: string, payload: ReviewDraftUpdatePayload) =>
    requestJson<ReviewQuestion>(`/reviews/questions/${questionId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  submitReviewDecision: (
    questionId: string,
    payload: {
      action: "approve" | "reject" | "draft";
      updates?: ReviewDraftUpdatePayload;
      reason?: string;
    }
  ) =>
    requestJson<ReviewQuestion>(`/reviews/questions/${questionId}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  reprocessQuestion: (
    questionId: string,
    model_tier: "economical" | "high_accuracy" = "high_accuracy"
  ) =>
    requestJson<ReviewQuestion>(`/reviews/questions/${questionId}/reprocess`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model_tier }),
    }),
  bulkReviewDecision: (payload: {
    question_ids: string[];
    action: "approve" | "reject" | "pending_review" | "archive";
    reason?: string;
  }) =>
    requestJson<{ updated_count: number }>("/reviews/bulk-decision", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listLibraryQuestions: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== null) qs.set(k, String(v));
    });
    return requestJson<LibraryListResponse>(`/library/questions?${qs.toString()}`);
  },
  updateLibraryQuestion: (questionId: string, payload: ReviewDraftUpdatePayload) =>
    requestJson<ReviewQuestion>(`/library/questions/${questionId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  archiveLibraryQuestion: (questionId: string) =>
    requestJson<ReviewQuestion>(`/library/questions/${questionId}/archive`, {
      method: "POST",
    }),
  restoreLibraryQuestion: (questionId: string) =>
    requestJson<ReviewQuestion>(`/library/questions/${questionId}/restore`, {
      method: "POST",
    }),
  deleteLibraryQuestion: (questionId: string) =>
    requestJson<void>(`/library/questions/${questionId}`, {
      method: "DELETE",
    }),
  detectLibraryDuplicates: (threshold = 0.72) =>
    requestJson<DuplicateReportResponse>(`/library/duplicates?threshold=${threshold}`),
  exportLibraryLatex: (payload: {
    question_ids: string[];
    title: string;
    include_answers: boolean;
    include_solutions: boolean;
  }) =>
    requestJson<LibraryLatexExportResponse>("/library/export-latex", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  createDirectLibraryQuestion: (payload: Record<string, unknown>) =>
    requestJson<ReviewQuestion>("/library/questions/direct", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  parseTexQuestions: (raw_tex: string) =>
    requestJson<ParsedTexQuestion[]>("/library/questions/parse-tex", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ raw_tex }),
    }),
  importTexQuestions: (payload: Record<string, unknown>) =>
    requestJson<ReviewQuestion[]>("/library/questions/import-tex", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  retrieveGeneratorReferences: (payload: Record<string, unknown>) =>
    requestJson<RetrievalBundleResponse>("/generator/retrieve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  generateModifiedQuestions: (payload: Record<string, unknown>) =>
    requestJson<ModifiedQuestion[]>("/generator/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  importModifiedQuestions: (payload: Record<string, unknown>) =>
    requestJson<ModifiedQuestion[]>("/generator/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listModifiedQuestions: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    return requestJson<ModifiedQuestion[]>(`/modified-questions?${qs.toString()}`);
  },
  updateModifiedQuestion: (id: string, payload: Record<string, unknown>) =>
    requestJson<ModifiedQuestion>(`/modified-questions/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  decideModifiedQuestion: (id: string, action: "approve" | "reject" | "pending_review" | "archive") =>
    requestJson<ModifiedQuestion>(`/modified-questions/${id}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action }),
    }),
  bulkDecideModifiedQuestions: (
    question_ids: string[],
    action: "approve" | "reject" | "pending_review" | "archive"
  ) =>
    requestJson<{ updated_count: number }>("/modified-questions/bulk-decision", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_ids, action }),
    }),
  deleteModifiedQuestion: (id: string) =>
    requestJson<void>(`/modified-questions/${id}`, { method: "DELETE" }),
  getCompilerStatus: () => requestJson<CompilerStatus>("/exports/compiler-status"),
  previewModuleTex: (payload: Record<string, unknown>) =>
    requestJson<{ latex_source: string; item_count: number }>("/exports/preview-tex", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  buildModuleDocument: (payload: Record<string, unknown>) =>
    requestJson<ExportDocument>("/exports/build", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listExports: () => requestJson<ExportDocument[]>("/exports"),
  deleteExport: (id: string) => requestJson<void>(`/exports/${id}`, { method: "DELETE" }),
  getExportDownloadUrl: (id: string, format: "tex" | "pdf") =>
    `${API_BASE_URL}/exports/${id}/download?format=${format}`,
  listBackups: () => requestJson<BackupItem[]>("/backups"),
  createBackup: (payload: { include_files: boolean; label?: string; upload_to_drive: boolean }) =>
    requestJson<BackupItem>("/backups", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getBackupDownloadUrl: (filename: string) =>
    `${API_BASE_URL}/backups/${encodeURIComponent(filename)}/download`,
  restoreBackup: (filename: string, confirm_text: string, restore_files = true) =>
    requestJson<RestoreResult>(`/backups/${encodeURIComponent(filename)}/restore`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirm_text, restore_files }),
    }),
  restoreUploadedBackup: (formData: FormData) =>
    requestJson<RestoreResult>("/backups/restore-upload", {
      method: "POST",
      body: formData,
    }),
  deleteBackup: (filename: string) =>
    requestJson<void>(`/backups/${encodeURIComponent(filename)}`, { method: "DELETE" }),
  checkIntegrity: () => requestJson<IntegrityReport>("/system/integrity"),
  getSystemLogs: (lines = 150, level?: string) => {
    const qs = new URLSearchParams({ lines: String(lines) });
    if (level) qs.set("level", level);
    return requestJson<SystemLogsResponse>(`/system/logs?${qs.toString()}`);
  },
  listTrash: () => requestJson<TrashListResponse>("/trash"),
  restoreTrashItem: (itemType: TrashItemType, id: string, restoreQuestions = true) =>
    requestJson<{ restored: boolean; item_type: string; id: string }>(
      `/trash/${itemType}/${id}/restore?restore_questions=${restoreQuestions}`,
      { method: "POST" }
    ),
  purgeTrashItem: (itemType: TrashItemType, id: string) =>
    requestJson<void>(`/trash/${itemType}/${id}`, { method: "DELETE" }),
  emptyTrash: () => requestJson<{ purged_count: number }>("/trash/empty", { method: "DELETE" }),
  listSuggestions: (
    params?:
      | "all"
      | SuggestionStatus
      | {
          status?: "all" | SuggestionStatus;
          category?: string;
          priority?: string;
          sort?: "priority_desc" | "newest" | "oldest";
        }
  ) => {
    const qs = new URLSearchParams();
    if (typeof params === "string") {
      qs.set("status", params);
    } else if (params) {
      if (params.status) qs.set("status", params.status);
      if (params.category && params.category !== "all") qs.set("category", params.category);
      if (params.priority && params.priority !== "all") qs.set("priority", params.priority);
      if (params.sort) qs.set("sort", params.sort);
    }
    return requestJson<SuggestionListResponse>(`/suggestions?${qs.toString()}`);
  },
  createSuggestion: (payload: {
    title: string;
    description: string;
    category: SuggestionCategory;
    priority: SuggestionPriority;
  }) =>
    requestJson<SuggestionItem>("/suggestions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateSuggestion: (
    id: string,
    payload: {
      title?: string;
      description?: string;
      category?: SuggestionCategory;
      priority?: SuggestionPriority;
      status?: SuggestionStatus;
      admin_note?: string | null;
    }
  ) =>
    requestJson<SuggestionItem>(`/suggestions/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteSuggestion: (id: string) =>
    requestJson<void>(`/suggestions/${id}`, { method: "DELETE" }),
  listActivityLogs: (params?: { entity_type?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.entity_type && params.entity_type !== "all") qs.set("entity_type", params.entity_type);
    if (params?.limit) qs.set("limit", String(params.limit));
    return requestJson<ActivityLogItem[]>(`/activity?${qs.toString()}`);
  },
  listMaterials: (params?: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== "" && v !== null) qs.set(k, String(v));
      });
    }
    return requestJson<MaterialListResponse>(`/materials?${qs.toString()}`);
  },
  createMaterial: (payload: {
    category_id?: string | null;
    year?: number | null;
    topic?: string | null;
    subtopic?: string | null;
    title?: string | null;
    material_type?: MaterialType;
    content_latex: string;
  }) =>
    requestJson<MaterialBlockItem>("/materials", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateMaterial: (id: string, payload: Record<string, unknown>) =>
    requestJson<MaterialBlockItem>(`/materials/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteMaterial: (id: string) =>
    requestJson<void>(`/materials/${id}`, { method: "DELETE" }),
  parseSmartTex: (raw_tex: string, filename?: string) =>
    requestJson<SmartParseResponse>("/materials/import/parse-tex", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ raw_tex, filename }),
    }),
  parseSmartTexUpload: (files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return requestJson<SmartParseResponse>("/materials/import/parse-upload", {
      method: "POST",
      body: fd,
    });
  },
  listTopics: () => requestJson<{ topics: string[] }>("/materials/topics"),
  addTopic: (name: string) =>
    requestJson<{ topic: string; topics: string[] }>("/materials/topics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }),
  commitSmartTexImport: (payload: {
    bundle_id?: string | null;
    source_filename?: string | null;
    category_id?: string | null;
    year?: number | null;
    default_topic?: string | null;
    default_topics?: string[];
    default_subtopic?: string | null;
    difficulty?: string;
    question_status?: "approved" | "pending_review";
    materials: ParsedMaterialCandidate[];
    questions: ParsedQuestionCandidate[];
  }) =>
    requestJson<SmartCommitResponse>("/materials/import/commit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  stageLatexBundle: (formData: FormData) =>
    requestJson<StagedLatexBundle>("/materials/import/stage-bundle", {
      method: "POST",
      body: formData,
    }),
  listLatexBundles: () => requestJson<StagedLatexBundle[]>("/materials/import/bundles"),
  deleteLatexBundle: (bundleId: string) =>
    requestJson<void>(`/materials/import/bundles/${bundleId}`, { method: "DELETE" }),
};
