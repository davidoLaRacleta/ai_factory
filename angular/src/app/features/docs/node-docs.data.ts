export interface ParamDoc {
  name: string;
  type: string;
  required: boolean;
  default?: string;
  description: string;
  example?: string;
  values?: string[];
}

export interface NodeDoc {
  type: string;
  color: string;
  icon: string;
  tagline: string;
  description: string;
  params: ParamDoc[];
  yamlExample: string;
}

export const NODE_DOCS: NodeDoc[] = [
  {
    type: 'input',
    color: '#4CAF50',
    icon: 'input',
    tagline: 'Entry point of the workflow',
    description:
      'The input node is the starting point of every workflow. It exposes one or more fields from the incoming execution payload and makes them available to downstream nodes. Every workflow must have at least one input node.',
    params: [
      {
        name: 'field_name',
        type: 'string',
        required: false,
        default: 'query',
        description: 'Name of the field to extract from the execution inputs payload.',
        example: 'query',
      },
      {
        name: 'required',
        type: 'boolean',
        required: false,
        default: 'true',
        description: 'Whether the workflow execution should fail if this field is missing from the payload.',
      },
      {
        name: 'default_value',
        type: 'any',
        required: false,
        description: 'Fallback value used when the field is absent and required is false.',
        example: '"default query"',
      },
    ],
    yamlExample: `- id: user_input
  type: input
  label: User Query
  config:
    field_name: query
    required: true`,
  },
  {
    type: 'output',
    color: '#2196F3',
    icon: 'output',
    tagline: 'Terminal node — defines the workflow result',
    description:
      'The output node marks the end of a workflow branch and specifies which field is returned as the execution result. A workflow can have multiple output nodes (e.g., for success and error paths).',
    params: [
      {
        name: 'field_name',
        type: 'string',
        required: false,
        default: 'response',
        description: "Name of the field from the previous node's outputs to use as the final result.",
        example: 'response',
      },
      {
        name: 'format',
        type: 'enum',
        required: false,
        default: 'text',
        description: 'Expected format of the output value.',
        values: ['text', 'json', 'markdown'],
      },
    ],
    yamlExample: `- id: final_answer
  type: output
  label: Final Answer
  config:
    field_name: response
    format: markdown`,
  },
  {
    type: 'llm',
    color: '#9C27B0',
    icon: 'psychology',
    tagline: 'Calls a large language model',
    description:
      'The LLM node sends a prompt to a language model and stores the text response. The prompt can be a static string, a Jinja2 template interpolating upstream outputs, or a reference to a saved Prompt from the Prompts library. Costs and token counts are tracked automatically.',
    params: [
      {
        name: 'model',
        type: 'string',
        required: true,
        description: 'Model identifier. Supports any Claude, OpenAI, or compatible model ID.',
        example: 'claude-sonnet-4-6',
        values: ['claude-opus-4-6', 'claude-sonnet-4-6', 'claude-haiku-4-5-20251001', 'gpt-4o', 'gpt-4o-mini'],
      },
      {
        name: 'prompt_template',
        type: 'string (Jinja2)',
        required: false,
        description: 'Inline Jinja2 template for the user prompt. Has access to all upstream node outputs via their node id.',
        example: 'Answer the question using the context below.\n\nContext: {{ retriever.documents }}\n\nQuestion: {{ user_input.query }}',
      },
      {
        name: 'prompt_ref',
        type: 'string',
        required: false,
        description: 'Name of a saved Prompt from the Prompts library. Takes precedence over prompt_template when both are set.',
        example: 'rag-answer-v3',
      },
      {
        name: 'system_prompt',
        type: 'string',
        required: false,
        description: 'Static system prompt sent before the user message.',
        example: 'You are a helpful assistant that answers questions in French.',
      },
      {
        name: 'temperature',
        type: 'float',
        required: false,
        default: '0.7',
        description: 'Sampling temperature between 0.0 (deterministic) and 2.0 (very creative).',
      },
      {
        name: 'max_tokens',
        type: 'integer',
        required: false,
        default: '1024',
        description: 'Maximum number of tokens to generate in the response.',
      },
      {
        name: 'output_field',
        type: 'string',
        required: false,
        default: 'response',
        description: 'Name of the output field where the model response text is stored.',
      },
    ],
    yamlExample: `- id: answer_llm
  type: llm
  label: Generate Answer
  config:
    model: claude-sonnet-4-6
    prompt_ref: rag-answer-v3
    system_prompt: You are a helpful assistant.
    temperature: 0.3
    max_tokens: 2048
    output_field: response`,
  },
  {
    type: 'retriever',
    color: '#FF9800',
    icon: 'search',
    tagline: 'Retrieves documents from a vector store',
    description:
      'The retriever node performs a semantic similarity search in a configured vector database collection and returns the top-k most relevant document chunks. Results are typically fed into an LLM node as context.',
    params: [
      {
        name: 'collection',
        type: 'string',
        required: true,
        description: 'Name of the vector database collection to search.',
        example: 'legal_documents_v2',
      },
      {
        name: 'top_k',
        type: 'integer',
        required: false,
        default: '5',
        description: 'Number of document chunks to return.',
      },
      {
        name: 'query_field',
        type: 'string',
        required: false,
        default: 'query',
        description: 'Name of the upstream field containing the search query.',
        example: 'expanded_query',
      },
      {
        name: 'score_threshold',
        type: 'float',
        required: false,
        description: 'Minimum cosine similarity score (0–1) to include a result. Documents below this threshold are discarded.',
        example: '0.6',
      },
      {
        name: 'output_field',
        type: 'string',
        required: false,
        default: 'documents',
        description: 'Name of the output field where the list of retrieved document objects is stored.',
      },
    ],
    yamlExample: `- id: doc_retriever
  type: retriever
  label: Retrieve Docs
  config:
    collection: legal_documents_v2
    top_k: 8
    query_field: query
    score_threshold: 0.55
    output_field: documents`,
  },
  {
    type: 'query_expansion',
    color: '#00BCD4',
    icon: 'expand',
    tagline: 'Generates alternative phrasings of a query',
    description:
      'The query_expansion node uses a language model to generate several semantically equivalent reformulations of the user query. Useful before retrieval to improve recall, especially for ambiguous or short queries.',
    params: [
      {
        name: 'model',
        type: 'string',
        required: false,
        default: 'claude-haiku-4-5-20251001',
        description: 'Model used to generate query variants. A fast/cheap model is recommended.',
        example: 'claude-haiku-4-5-20251001',
      },
      {
        name: 'num_expansions',
        type: 'integer',
        required: false,
        default: '3',
        description: 'Number of alternative query formulations to generate.',
      },
      {
        name: 'query_field',
        type: 'string',
        required: false,
        default: 'query',
        description: 'Upstream field containing the original query string.',
      },
      {
        name: 'output_field',
        type: 'string',
        required: false,
        default: 'expanded_query',
        description: 'Output field where the best (or concatenated) expanded query is stored.',
      },
      {
        name: 'strategy',
        type: 'enum',
        required: false,
        default: 'best',
        description: 'How to combine generated variants.',
        values: ['best', 'concat', 'all'],
      },
    ],
    yamlExample: `- id: expand_query
  type: query_expansion
  label: Expand Query
  config:
    model: claude-haiku-4-5-20251001
    num_expansions: 4
    query_field: query
    output_field: expanded_query
    strategy: best`,
  },
  {
    type: 'reranker',
    color: '#795548',
    icon: 'sort',
    tagline: 'Re-scores and filters retrieved documents',
    description:
      'The reranker node applies a cross-encoder or LLM-based scoring model to re-order a list of documents by relevance to the query. Use it after retrieval to improve precision before passing context to an LLM.',
    params: [
      {
        name: 'model',
        type: 'string',
        required: false,
        default: 'cross-encoder/ms-marco-MiniLM-L-6-v2',
        description: 'Reranker model identifier. Supports HuggingFace cross-encoders and compatible APIs.',
        example: 'cross-encoder/ms-marco-MiniLM-L-6-v2',
      },
      {
        name: 'top_k',
        type: 'integer',
        required: false,
        default: '3',
        description: 'Number of top-ranked documents to keep after reranking.',
      },
      {
        name: 'docs_field',
        type: 'string',
        required: false,
        default: 'documents',
        description: 'Upstream field containing the list of document objects to rerank.',
      },
      {
        name: 'query_field',
        type: 'string',
        required: false,
        default: 'query',
        description: 'Upstream field containing the query string used for scoring.',
      },
      {
        name: 'output_field',
        type: 'string',
        required: false,
        default: 'documents',
        description: 'Output field where the reranked and filtered document list is stored.',
      },
    ],
    yamlExample: `- id: rerank_docs
  type: reranker
  label: Rerank Results
  config:
    model: cross-encoder/ms-marco-MiniLM-L-6-v2
    top_k: 3
    docs_field: documents
    query_field: query
    output_field: documents`,
  },
  {
    type: 'prompt',
    color: '#607D8B',
    icon: 'edit_note',
    tagline: 'Renders a Jinja2 prompt template',
    description:
      'The prompt node renders a Jinja2 template (inline or from the Prompts library) using upstream node outputs as variables. The result is a formatted string ready to be consumed by an LLM node. This keeps prompt logic separate from LLM configuration.',
    params: [
      {
        name: 'template',
        type: 'string (Jinja2)',
        required: false,
        description: "Inline Jinja2 template string. Use {{ node_id.field }} to reference upstream outputs.",
        example: 'Context:\n{% for doc in retriever.documents %}- {{ doc.text }}\n{% endfor %}\nQuestion: {{ user_input.query }}',
      },
      {
        name: 'prompt_ref',
        type: 'string',
        required: false,
        description: 'Name of a saved Prompt from the Prompts library. Takes precedence over the inline template.',
        example: 'rag-context-v2',
      },
      {
        name: 'output_field',
        type: 'string',
        required: false,
        default: 'prompt',
        description: "Field name where the rendered prompt string is stored.",
      },
    ],
    yamlExample: `- id: build_prompt
  type: prompt
  label: Build Prompt
  config:
    prompt_ref: rag-context-v2
    output_field: rendered_prompt`,
  },
  {
    type: 'transform',
    color: '#009688',
    icon: 'transform',
    tagline: 'Maps, filters, or reshapes data between nodes',
    description:
      'The transform node applies a data transformation using a built-in operation or a Jinja2 expression. Use it to extract a sub-field, concatenate strings, format a list, or adapt the output of one node to the expected input of another.',
    params: [
      {
        name: 'operation',
        type: 'enum',
        required: false,
        default: 'template',
        description: 'Built-in operation to apply.',
        values: ['template', 'concat', 'extract', 'join', 'format_docs'],
      },
      {
        name: 'input_field',
        type: 'string',
        required: true,
        description: 'Source field (dot notation supported, e.g. retriever.documents).',
        example: 'retriever.documents',
      },
      {
        name: 'output_field',
        type: 'string',
        required: true,
        description: "Destination field name in this node's outputs.",
        example: 'context',
      },
      {
        name: 'template',
        type: 'string (Jinja2)',
        required: false,
        description: 'Jinja2 expression used when operation is "template".',
        example: '{% for d in input %}{{ d.text }}\n{% endfor %}',
      },
      {
        name: 'separator',
        type: 'string',
        required: false,
        default: '"\\n\\n"',
        description: 'Separator string used when operation is "join" or "concat".',
      },
    ],
    yamlExample: `- id: format_context
  type: transform
  label: Format Context
  config:
    operation: format_docs
    input_field: reranker.documents
    output_field: context
    separator: "\\n---\\n"`,
  },
  {
    type: 'http',
    color: '#F44336',
    icon: 'http',
    tagline: 'Makes an HTTP request to an external API',
    description:
      'The http node performs an outbound HTTP request and stores the response. Useful for integrating external services, webhooks, or APIs (e.g., fetching data, posting results). The request body and URL support Jinja2 templating.',
    params: [
      {
        name: 'url',
        type: 'string (Jinja2)',
        required: true,
        description: 'Target URL. Supports Jinja2 interpolation for dynamic paths.',
        example: 'https://api.example.com/search?q={{ user_input.query }}',
      },
      {
        name: 'method',
        type: 'enum',
        required: false,
        default: 'POST',
        description: 'HTTP method.',
        values: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
      },
      {
        name: 'headers',
        type: 'object',
        required: false,
        description: 'Static key-value pairs added to the request headers.',
        example: '{ "Authorization": "Bearer secret", "Content-Type": "application/json" }',
      },
      {
        name: 'body_template',
        type: 'string (Jinja2)',
        required: false,
        description: 'Jinja2 template for the request body (serialised as JSON).',
        example: '{ "query": "{{ user_input.query }}", "top_k": 5 }',
      },
      {
        name: 'output_field',
        type: 'string',
        required: false,
        default: 'response',
        description: 'Field where the parsed JSON response body is stored.',
      },
      {
        name: 'timeout',
        type: 'integer',
        required: false,
        default: '30',
        description: 'Request timeout in seconds.',
      },
    ],
    yamlExample: `- id: external_api
  type: http
  label: Call External API
  config:
    url: https://api.example.com/enrich
    method: POST
    headers:
      Content-Type: application/json
    body_template: '{"text": "{{ user_input.query }}"}'
    output_field: enrichment
    timeout: 15`,
  },
  {
    type: 'condition',
    color: '#FFC107',
    icon: 'call_split',
    tagline: 'Branches the workflow based on a condition',
    description:
      'The condition node evaluates a boolean expression against upstream data. Depending on the result, it routes execution to one of two downstream branches. Use it to implement fallback logic, quality gates, or multi-path flows.',
    params: [
      {
        name: 'field',
        type: 'string',
        required: true,
        description: 'Dot-notation path to the field to evaluate (e.g. retriever.documents).',
        example: 'retriever.documents',
      },
      {
        name: 'operator',
        type: 'enum',
        required: true,
        description: 'Comparison operator.',
        values: ['eq', 'ne', 'gt', 'gte', 'lt', 'lte', 'contains', 'not_contains', 'exists', 'not_exists', 'empty', 'not_empty'],
      },
      {
        name: 'value',
        type: 'any',
        required: false,
        description: 'Value to compare against. Not required for "exists", "empty" and related operators.',
        example: '0',
      },
      {
        name: 'true_branch',
        type: 'string',
        required: false,
        description: 'ID of the node to execute when the condition is true.',
        example: 'answer_llm',
      },
      {
        name: 'false_branch',
        type: 'string',
        required: false,
        description: 'ID of the node to execute when the condition is false.',
        example: 'fallback_output',
      },
    ],
    yamlExample: `- id: check_docs
  type: condition
  label: Docs Found?
  config:
    field: retriever.documents
    operator: not_empty
    true_branch: answer_llm
    false_branch: fallback_output`,
  },
];
