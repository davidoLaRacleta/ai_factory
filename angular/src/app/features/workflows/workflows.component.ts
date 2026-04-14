import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatChipsModule } from '@angular/material/chips';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ApiService } from '../../core/api.service';
import { Workflow } from '../../core/models';
import { environment } from '../../../environments/environment';

@Component({
  selector: 'app-workflows',
  standalone: true,
  imports: [
    CommonModule, RouterLink, FormsModule,
    MatCardModule, MatButtonModule, MatIconModule, MatDialogModule,
    MatFormFieldModule, MatInputModule, MatChipsModule, MatSnackBarModule, MatTabsModule,
    MatExpansionModule, MatTooltipModule,
  ],
  template: `
    <div class="page-container">
      <div style="display:flex; align-items:center; gap:12px; margin-bottom:24px">
        <button mat-icon-button routerLink="/use-cases" style="color:#fff"><mat-icon>arrow_back</mat-icon></button>
        <h1 style="margin:0">Workflows — {{ ucId }}</h1>
        <span style="flex:1"></span>
        <button mat-raised-button color="primary" (click)="showCreate.set(true)">
          <mat-icon>add</mat-icon> Nouveau workflow
        </button>
      </div>

      <!-- Create form -->
      @if (showCreate()) {
        <mat-card style="margin-bottom:24px">
          <mat-card-header><mat-card-title>Créer un workflow via YAML</mat-card-title></mat-card-header>
          <mat-card-content>
            <mat-form-field style="width:100%; margin-top:12px">
              <mat-label>Nom</mat-label>
              <input matInput [(ngModel)]="newName">
            </mat-form-field>
            <mat-form-field style="width:100%">
              <mat-label>Description</mat-label>
              <input matInput [(ngModel)]="newDesc">
            </mat-form-field>
            <textarea [(ngModel)]="newYaml"
              style="width:100%; height:300px; background:#1e1e2e; color:#cdd6f4;
                     border:1px solid #333; font-family:monospace; font-size:0.8rem;
                     padding:12px; resize:vertical; outline:none; border-radius:4px;"
              placeholder="Collez votre YAML ici..."></textarea>
            <div style="display:flex; gap:8px; margin-top:12px">
              <button mat-raised-button color="primary" (click)="createWorkflow()">Créer</button>
              <button mat-button (click)="showCreate.set(false)">Annuler</button>
            </div>
          </mat-card-content>
        </mat-card>
      }

      <!-- Workflow list -->
      <div class="card-grid" style="grid-template-columns: repeat(2, 1fr)">
        @for (wf of workflows(); track wf.id) {
          <mat-card>
            <mat-card-header>
              <mat-card-title>{{ wf.name }}</mat-card-title>
              <mat-card-subtitle>v{{ wf.version }}</mat-card-subtitle>
              <span style="margin-left:auto">
                <span [class]="'node-chip node-' + wf.status">{{ wf.status }}</span>
              </span>
            </mat-card-header>
            <mat-card-content>
              <p style="color:#aaa">{{ wf.description || 'Pas de description.' }}</p>
              <p style="font-size:0.8rem; color:#666">
                {{ wf.definition.nodes.length || 0 }} noeuds ·
                {{ wf.definition.edges.length || 0 }} connexions
              </p>

              <!-- API snippet -->
              <mat-expansion-panel style="background:#0d0d1a; margin-top:12px" hideToggle>
                <mat-expansion-panel-header style="padding:8px 12px">
                  <mat-panel-title style="color:#7c4dff; font-size:0.8rem; font-weight:600; display:flex; align-items:center; gap:6px">
                    <mat-icon style="font-size:14px; width:14px; height:14px; line-height:14px">api</mat-icon>
                    API
                    <span matTooltip="Copier l'URL"
                      (click)="copy(endpointUrl(wf.id)); $event.stopPropagation()"
                      style="display:inline-flex; align-items:center; cursor:pointer; color:#7c4dff; opacity:0.7"
                      onmouseenter="this.style.opacity='1'" onmouseleave="this.style.opacity='0.7'">
                      <mat-icon style="font-size:14px; width:14px; height:14px; line-height:14px">content_copy</mat-icon>
                    </span>
                  </mat-panel-title>
                  <mat-panel-description style="color:#666; font-size:0.75rem; justify-content:flex-end">
                    Cliquez pour voir
                  </mat-panel-description>
                </mat-expansion-panel-header>

                <div style="padding:8px 4px; font-size:0.72rem">
                  <div style="display:flex; align-items:center; gap:8px; margin-bottom:8px">
                    <span style="color:#7c4dff; font-weight:600">POST</span>
                    <code style="color:#cdd6f4; word-break:break-all; flex:1">{{ endpointUrl(wf.id) }}</code>
                    <button mat-icon-button style="width:24px; height:24px; flex-shrink:0"
                      matTooltip="Copier l'URL" (click)="copy(endpointUrl(wf.id))">
                      <mat-icon style="font-size:14px; width:14px; height:14px">content_copy</mat-icon>
                    </button>
                  </div>
                  <pre style="margin:0; color:#888; white-space:pre-wrap; background:#0a0a14; padding:8px; border-radius:4px">{{ curlSnippet(wf.id) }}</pre>
                  <button mat-button style="font-size:0.7rem; padding:0; margin-top:6px; color:#7c4dff"
                    (click)="copy(curlSnippet(wf.id))">
                    <mat-icon style="font-size:13px; vertical-align:middle">content_copy</mat-icon>
                    Copier le curl
                  </button>
                </div>
              </mat-expansion-panel>
            </mat-card-content>
            <mat-card-actions>
              <a mat-button [routerLink]="['/use-cases', ucId, 'workflows', wf.id]" color="primary">
                <mat-icon>edit</mat-icon> Éditer
              </a>
              <a mat-button [routerLink]="['/use-cases', ucId, 'workflows', wf.id, 'executions']">
                <mat-icon>play_arrow</mat-icon> Exécuter
              </a>
              <button mat-icon-button color="warn" (click)="deleteWorkflow(wf.id)">
                <mat-icon>delete</mat-icon>
              </button>
            </mat-card-actions>
          </mat-card>
        } @empty {
          <div style="grid-column:1/-1; text-align:center; padding:48px; color:#666">
            <mat-icon style="font-size:48px">account_tree</mat-icon>
            <p>Aucun workflow. Créez-en un.</p>
          </div>
        }
      </div>
    </div>
  `,
})
export class WorkflowsComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly snack = inject(MatSnackBar);

  ucId = '';
  workflows = signal<Workflow[]>([]);
  showCreate = signal(false);
  newName = '';
  newDesc = '';
  newYaml = '';

  endpointUrl(wfId: string): string {
    return `${environment.apiUrl}/use-cases/${this.ucId}/workflows/${wfId}/executions/`;
  }

  curlSnippet(wfId: string): string {
    return `curl -X POST "${this.endpointUrl(wfId)}" \\\n  -H "Content-Type: application/json" \\\n  -d '{"inputs": {"query": "..."} }'`;
  }

  copy(text: string) {
    navigator.clipboard.writeText(text);
    this.snack.open('Copié ✓', '', { duration: 2000 });
  }

  ngOnInit() {
    this.ucId = this.route.snapshot.paramMap.get('id')!;
    this.load();
  }

  load() {
    this.api.getWorkflows(this.ucId).subscribe(wfs => this.workflows.set(wfs));
  }

  createWorkflow() {
    this.api.createWorkflow(this.ucId, {
      name: this.newName,
      description: this.newDesc || undefined,
      yaml_source: this.newYaml || undefined,
    }).subscribe({
      next: () => {
        this.snack.open('Workflow créé ✓', '', { duration: 3000 });
        this.showCreate.set(false);
        this.load();
      },
      error: e => this.snack.open(`Erreur: ${e.error?.detail ?? e.message}`, '', { duration: 5000 }),
    });
  }

  deleteWorkflow(id: string) {
    if (!confirm('Supprimer ce workflow ?')) return;
    this.api.deleteWorkflow(this.ucId, id).subscribe({
      next: () => { this.snack.open('Supprimé', '', { duration: 2000 }); this.load(); },
      error: e => this.snack.open(`Erreur: ${e.message}`, '', { duration: 5000 }),
    });
  }
}
