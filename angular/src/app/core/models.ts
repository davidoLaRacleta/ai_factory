// ─── Domain Models ────────────────────────────────────────────────────────────

export interface UseCase {
  id: string;
  name: string;
  description?: string;
  client?: string;
  project?: string;
  tags: string[];
  status: 'active' | 'inactive' | 'archived';
  owner_id?: string;
  created_at: string;
  updated_at: string;
}

export interface ConditionRule {
  node_id: string;
  field: string;
  operator: string;
  value: unknown;
}

export interface NodeDependency {
  node_id: string;
  conditions: ConditionRule[];
  condition_logic: 'AND' | 'OR';
}

export interface WorkflowNode {
  id: string;
  type: string;
  label?: string;
  config: Record<string, unknown>;
  depends_on: NodeDependency[];
  position?: { x: number; y: number };
}

export interface WorkflowEdge {
  from: string;
  to: string;
  label?: string;
}

export interface WorkflowDefinition {
  name: string;
  description?: string;
  version: string;
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
  global_config: Record<string, unknown>;
}

export interface Workflow {
  id: string;
  use_case_id: string;
  name: string;
  description?: string;
  version: string;
  status: 'draft' | 'published' | 'deprecated';
  definition: WorkflowDefinition;
  yaml_source?: string;
  created_at: string;
  updated_at: string;
}

export interface NodeLog {
  id: string;
  node_id: string;
  node_type: string;
  status: 'success' | 'failed' | 'skipped';
  inputs?: Record<string, unknown>;
  outputs?: Record<string, unknown>;
  error?: string;
  model?: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  duration_ms?: number;
  started_at?: string;
  completed_at?: string;
}

export interface Execution {
  id: string;
  workflow_id: string;
  use_case_id: string;
  status: 'pending' | 'running' | 'success' | 'failed' | 'cancelled';
  inputs?: Record<string, unknown>;
  outputs?: Record<string, unknown>;
  error?: string;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  duration_ms?: number;
  started_at?: string;
  completed_at?: string;
  created_at: string;
  node_logs?: NodeLog[];
}

export interface Prompt {
  id: string;
  name: string;
  description?: string;
  template: string;
  variables: string[];
  version: number;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface MonitoringDashboard {
  period_days: number;
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  by_use_case: {
    use_case_id: string;
    use_case_name: string;
    total_executions: number;
    total_input_tokens: number;
    total_output_tokens: number;
    total_cost_usd: number;
  }[];
  daily_costs: { date: string; cost_usd: number; executions: number }[];
}
