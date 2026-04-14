import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import {
  UseCase, Workflow, Execution, Prompt,
  MonitoringDashboard,
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiUrl;

  // ── Use Cases ──────────────────────────────────────────────────────────────
  getUseCases(): Observable<UseCase[]> {
    return this.http.get<UseCase[]>(`${this.base}/use-cases/`);
  }

  getUseCase(id: string): Observable<UseCase> {
    return this.http.get<UseCase>(`${this.base}/use-cases/${id}`);
  }

  createUseCase(data: Partial<UseCase>): Observable<UseCase> {
    return this.http.post<UseCase>(`${this.base}/use-cases/`, data);
  }

  updateUseCase(id: string, data: Partial<UseCase>): Observable<UseCase> {
    return this.http.patch<UseCase>(`${this.base}/use-cases/${id}`, data);
  }

  deleteUseCase(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/use-cases/${id}`);
  }

  // ── Workflows ──────────────────────────────────────────────────────────────
  getWorkflows(ucId: string): Observable<Workflow[]> {
    return this.http.get<Workflow[]>(`${this.base}/use-cases/${ucId}/workflows/`);
  }

  getWorkflow(ucId: string, wfId: string): Observable<Workflow> {
    return this.http.get<Workflow>(`${this.base}/use-cases/${ucId}/workflows/${wfId}`);
  }

  createWorkflow(ucId: string, data: { name: string; description?: string; yaml_source?: string; definition?: object }): Observable<Workflow> {
    return this.http.post<Workflow>(`${this.base}/use-cases/${ucId}/workflows/`, data);
  }

  updateWorkflow(ucId: string, wfId: string, data: Partial<Workflow>): Observable<Workflow> {
    return this.http.patch<Workflow>(`${this.base}/use-cases/${ucId}/workflows/${wfId}`, data);
  }

  deleteWorkflow(ucId: string, wfId: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/use-cases/${ucId}/workflows/${wfId}`);
  }

  getWorkflowYaml(ucId: string, wfId: string): Observable<{ yaml: string }> {
    return this.http.get<{ yaml: string }>(`${this.base}/use-cases/${ucId}/workflows/${wfId}/yaml`);
  }

  // ── Executions ─────────────────────────────────────────────────────────────
  runWorkflow(ucId: string, wfId: string, inputs: Record<string, unknown>): Observable<Execution> {
    return this.http.post<Execution>(
      `${this.base}/use-cases/${ucId}/workflows/${wfId}/executions/`,
      { inputs },
    );
  }

  getExecutions(ucId: string, wfId: string, limit = 20): Observable<Execution[]> {
    const params = new HttpParams().set('limit', limit);
    return this.http.get<Execution[]>(
      `${this.base}/use-cases/${ucId}/workflows/${wfId}/executions/`,
      { params },
    );
  }

  getExecution(ucId: string, wfId: string, execId: string): Observable<Execution> {
    return this.http.get<Execution>(
      `${this.base}/use-cases/${ucId}/workflows/${wfId}/executions/${execId}`,
    );
  }

  // ── Prompts ────────────────────────────────────────────────────────────────
  getPrompts(): Observable<Prompt[]> {
    return this.http.get<Prompt[]>(`${this.base}/prompts/`);
  }

  createPrompt(data: Partial<Prompt>): Observable<Prompt> {
    return this.http.post<Prompt>(`${this.base}/prompts/`, data);
  }

  updatePrompt(id: string, data: Partial<Prompt>): Observable<Prompt> {
    return this.http.patch<Prompt>(`${this.base}/prompts/${id}`, data);
  }

  deletePrompt(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/prompts/${id}`);
  }

  renderPrompt(promptId: string, variables: Record<string, string>): Observable<{ rendered: string }> {
    return this.http.post<{ rendered: string }>(`${this.base}/prompts/${promptId}/render`, variables);
  }

  // ── Monitoring ─────────────────────────────────────────────────────────────
  getDashboard(periodDays = 30): Observable<MonitoringDashboard> {
    const params = new HttpParams().set('period_days', periodDays);
    return this.http.get<MonitoringDashboard>(`${this.base}/monitoring/dashboard`, { params });
  }

  getUseCaseStats(ucId: string, periodDays = 30): Observable<unknown> {
    const params = new HttpParams().set('period_days', periodDays);
    return this.http.get(`${this.base}/monitoring/use-cases/${ucId}`, { params });
  }
}
