import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', redirectTo: '/dashboard', pathMatch: 'full' },
  {
    path: 'dashboard',
    loadComponent: () => import('./features/monitoring/dashboard.component').then(m => m.DashboardComponent),
  },
  {
    path: 'use-cases',
    loadComponent: () => import('./features/use-cases/use-cases.component').then(m => m.UseCasesComponent),
  },
  {
    path: 'use-cases/:id/workflows',
    loadComponent: () => import('./features/workflows/workflows.component').then(m => m.WorkflowsComponent),
  },
  {
    path: 'use-cases/:ucId/workflows/:wfId',
    loadComponent: () => import('./features/workflows/workflow-editor.component').then(m => m.WorkflowEditorComponent),
  },
  {
    path: 'use-cases/:ucId/workflows/:wfId/executions',
    loadComponent: () => import('./features/executions/executions.component').then(m => m.ExecutionsComponent),
  },
  {
    path: 'prompts',
    loadComponent: () => import('./features/prompts/prompts.component').then(m => m.PromptsComponent),
  },
  {
    path: 'monitoring',
    loadComponent: () => import('./features/monitoring/dashboard.component').then(m => m.DashboardComponent),
  },
  {
    path: 'docs',
    loadComponent: () => import('./features/docs/docs.component').then(m => m.DocsComponent),
  },
];
