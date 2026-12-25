export interface GraphNode {
  id: string;
  label: string;
  type: "paper" | "author" | "algorithm" | "dataset" | "metric";
  year?: string;
  is_retracted?: boolean;
  cited_by_count?: number;
  influence_score?: number;
  quote?: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  relation: string;
  weight: number;
}

export interface TimelineBucket {
  year: string;
  paper_count: number;
  top_methods: string[];
  sample_titles: string[];
}

export interface MatrixCell {
  value: string;
  quote?: string;
  verified?: boolean;
}

export interface ComparisonMatrixRow {
  work_id: string;
  title: string;
  year: string;
  venue: string;
  url: string;
  objective: MatrixCell;
  method: MatrixCell;
  dataset_and_size: MatrixCell;
  algorithms: MatrixCell;
  metrics: MatrixCell;
  limitations: MatrixCell;
  findings: MatrixCell;
  reliability_score: number;
  is_retracted: boolean;
}

export interface ReliabilityItem {
  work_id: string;
  title: string;
  year: string;
  venue: string;
  doi: string;
  peer_review_status: string;
  cited_by_count: number;
  metadata_completeness: number;
  is_retracted: boolean;
  reliability_score: number;
  alert?: string | null;
}

export interface DiscoveryBundle {
  notebook_id: string;
  work_count: number;
  knowledge_graph: {
    nodes: GraphNode[];
    edges: GraphEdge[];
  };
  citation_network: {
    internal_citation_edges: GraphEdge[];
    commonly_cited_refs: { openalex_id: string; citing_work_ids: string[]; count: number }[];
    influential_works: GraphNode[];
  };
  timeline: {
    disclaimer: string;
    buckets: TimelineBucket[];
    emerging_approaches: string[];
    declining_approaches: string[];
  };
  comparison_matrix: ComparisonMatrixRow[];
  reliability_report: ReliabilityItem[];
  retraction_alerts: ReliabilityItem[];
}
