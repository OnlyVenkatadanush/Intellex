export type MatchLabel = "same" | "different";

export interface IdeaSpec {
  problem: string;
  method: string;
  data: string;
  domain: string;
  search_queries?: string[];
}

export interface NotebookPdf {
  id: string;
  filename: string;
  size_bytes: number;
  total_tokens: number;
  chunk_count: number;
  selected: boolean;
  summary?: string | null;
  reused?: boolean;
}

export interface ClosestWork {
  work_id: string;
  rank: number;
  title: string;
  authors: string[];
  year: string;
  venue: string;
  source_provider: string;
  url: string;
  doi?: string | null;
  has_full_text: boolean;
  similarity_score: number;
  problem_match: MatchLabel;
  problem_rationale: string;
  method_match: MatchLabel;
  method_rationale: string;
  data_match: MatchLabel;
  data_rationale: string;
  domain_match: MatchLabel;
  domain_rationale: string;
  cited_passage_id?: string | null;
  cited_quote: string;
  cited_passage_full?: string;
  source_scope: "abstract" | "full_text" | string;
  verified: boolean;
  retry_count: number;
}

export interface ResearchGap {
  id: string;
  title: string;
  description: string;
  supporting_work_ids: string[];
  cited_quote?: string | null;
  source_scope?: string | null;
  verified: boolean;
}

export interface RefinedTopic {
  id: string;
  rank: number;
  title: string;
  hypothesis: string;
  method_delta: string;
  data_plan: string;
  supporting_work_ids: string[];
  cited_quote?: string | null;
  source_scope?: string | null;
  verified: boolean;
}

export interface ChatCitation {
  passage_id: string;
  source_title: string;
  source_url?: string;
  source_scope: string;
  chunk_index: number;
  score: number;
  text: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: ChatCitation[];
  created_at?: string | null;
}

export interface ExecutionEvent {
  id?: string;
  stage: string;
  status: string;
  message: string;
  metadata?: Record<string, unknown>;
  created_at?: string | null;
}

export interface SimilarityTreeNode {
  label: string;
  node_type: string;
  work_id?: string;
  similarity?: number;
  same_count?: number;
  fields?: Record<string, MatchLabel>;
  source_scope?: string;
  cited_quote?: string;
  url?: string;
  description?: string;
  hypothesis?: string;
  children?: SimilarityTreeNode[];
}

export interface SimilarityScatterPoint {
  id: string;
  title: string;
  x: number;
  y: number;
  similarity: number;
  is_idea: boolean;
  source_scope: string;
}

export interface SimilarityMapData {
  tree: SimilarityTreeNode | null;
  scatter: SimilarityScatterPoint[];
}

export interface SourceHealthItem {
  status: string;
  count: number;
  errors?: string[];
}

export interface NotebookSummary {
  id: string;
  title: string;
  raw_idea: string;
  status: string;
  no_close_match: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface NotebookDetail {
  id: string;
  title: string;
  raw_idea: string;
  status: string;
  no_close_match: boolean;
  report_summary?: string | null;
  source_health: Record<string, SourceHealthItem>;
  similarity_map: SimilarityMapData;
  error_message?: string | null;
  created_at?: string | null;
  idea_spec: IdeaSpec;
  pdfs: NotebookPdf[];
  closest_works: ClosestWork[];
  gaps: ResearchGap[];
  refined_topics: RefinedTopic[];
  chat_messages: ChatMessage[];
  events: ExecutionEvent[];
}
