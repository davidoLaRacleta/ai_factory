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
import { MatTabsModule } from '@angular/material/tabs';
import { ApiService } from '../../core/api.service';
import { Workflow } from '../../core/models';

@Component({
  selector: 'app-workflows',
  standalone: true,
  imports: [
    CommonModule, RouterLink, FormsModule,
    MatCardModule, MatButtonModule, MatIconModule, MatDialogModule,
    MatFormFieldModule, MatInputModule, MatChipsModule, MatSnackBarModule, MatTabsModule,
  ],
  template: `
    <div class="page-container">
      <div style="display:flex; align-items:center; gap:12px; margin-bottom:24px">
        <button mat-icon-button routerLink="/use-cases"><mat-icon>arrow_back</mat-icon></button>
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
      <div class="card-grid">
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
                {{ wf.definition.nodes?.length || 0 }} noeuds ·
                {{ wf.definition.edges?.length || 0 }} connexions
              </p>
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
