export interface ClassifiedGap {
  id: string;
  title: string;
  gap_type: string;
  description: string;
  cited_quote: string;
  source_scope: string;
  supporting_count: number;
  contradicting_count: number;
  recency_score: number;
  source_diversity: number;
  confidence: number;
  evidence_status: string;
}

export interface NoveltyComponent {
  component: string;
  user_text: string;
  overlap_score: number;
  status: string;
  closest_paper_title: string;
  supporting_quote: string;
}

export interface MethodologyBundle {
  notebook_id: string;
  classified_gaps: ClassifiedGap[];
  novelty_assessment: {
    disclaimer: string;
    components: NoveltyComponent[];
    challenging_works: { component: string; title: string; year: string; overlap_score: number; quote: string }[];
    differentiation_experiments: string[];
  };
  methodology_assistant: {
    generator: {
      recommended_baselines: string[];
      recommended_metrics: string[];
      validation_setup: string;
    };
    critic_flags: { id: string; title: string; severity: string; message: string; alternative: string }[];
    experiment_plan: { experiment: string; purpose: string }[];
    reproducibility_audit: {
      source_title: string;
      source_type: string;
      score: number;
      checks: { item: string; status: string }[];
    }[];
  };
}

export interface StudioInsights {
  contradictions: {
    label: string;
    metric: string;
    paper_a: { title: string; year: string; claim: string };
    paper_b: { title: string; year: string; claim: string };
    possible_reasons: string;
  }[];
  annotations: {
    source_title: string;
    source_type: string;
    items: { category: string; text: string }[];
  }[];
}

export interface MemoryItem {
  id: string;
  memory_type: "note" | "decision" | "rejected_method" | "open_question";
  content: string;
  created_at: string | null;
}

export interface DraftVerifyResult {
  sentence_checks: {
    sentence: string;
    verdict: string;
    score: number;
    matched_source: string;
    matched_quote: string;
    reasons: string[];
  }[];
  quality_flags: string[];
}
