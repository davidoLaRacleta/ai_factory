import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { ApiService } from '../../core/api.service';
import { Prompt } from '../../core/models';

@Component({
  selector: 'app-prompts',
  standalone: true,
  imports: [
    CommonModule, FormsModule,
    MatCardModule, MatButtonModule, MatIconModule,
    MatFormFieldModule, MatInputModule, MatExpansionModule, MatSnackBarModule,
  ],
  template: `
    <div class="page-container">
      <div style="display:flex; align-items:center; margin-bottom:24px">
        <h1 style="margin:0">Gestion des Prompts</h1>
        <span style="flex:1"></span>
        <button mat-raised-button color="primary" (click)="showCreate.set(!showCreate())">
          <mat-icon>add</mat-icon> Nouveau
        </button>
      </div>

      @if (showCreate()) {
        <mat-card style="margin-bottom:24px">
          <mat-card-header><mat-card-title>Créer un prompt</mat-card-title></mat-card-header>
          <mat-card-content>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:12px">
              <mat-form-field>
                <mat-label>Nom *</mat-label>
                <input matInput [(ngModel)]="newName" placeholder="rag_answer_fr">
              </mat-form-field>
              <mat-form-field>
                <mat-label>Variables (virgule)</mat-label>
                <input matInput [(ngModel)]="newVars" placeholder="query, context">
              </mat-form-field>
              <mat-form-field style="grid-column:1/-1">
                <mat-label>Description</mat-label>
                <input matInput [(ngModel)]="newDesc">
              </mat-form-field>
            </div>
            <textarea [(ngModel)]="newTemplate"
              style="width:100%; height:200px; background:#1e1e2e; color:#cdd6f4;
                     border:1px solid #333; font-family:monospace; font-size:0.8rem;
                     padding:12px; resize:vertical; outline:none; border-radius:4px;"
              [placeholder]="templatePlaceholder"></textarea>
            <div style="display:flex; gap:8px; margin-top:12px">
              <button mat-raised-button color="primary" (click)="create()">Créer</button>
              <button mat-button (click)="showCreate.set(false)">Annuler</button>
            </div>
          </mat-card-content>
        </mat-card>
      }

      @for (p of prompts(); track p.id) {
        <mat-expansion-panel style="margin-bottom:8px">
          <mat-expansion-panel-header>
            <mat-panel-title><strong>{{ p.name }}</strong></mat-panel-title>
            <mat-panel-description>
              v{{ p.version }} · {{ p.variables.join(', ') }}
            </mat-panel-description>
          </mat-expansion-panel-header>

          @if (editingId() === p.id) {
            <!-- Edit form -->
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:12px">
              <mat-form-field style="grid-column:1/-1">
                <mat-label>Description</mat-label>
                <input matInput [(ngModel)]="editDesc">
              </mat-form-field>
              <mat-form-field style="grid-column:1/-1">
                <mat-label>Variables (virgule)</mat-label>
                <input matInput [(ngModel)]="editVars">
              </mat-form-field>
            </div>
            <textarea [(ngModel)]="editTemplate"
              style="width:100%; height:200px; background:#1e1e2e; color:#cdd6f4;
                     border:1px solid #333; font-family:monospace; font-size:0.8rem;
                     padding:12px; resize:vertical; outline:none; border-radius:4px;"></textarea>
            <div style="display:flex; gap:8px; margin-top:12px">
              <button mat-raised-button color="primary" (click)="save(p)">Enregistrer</button>
              <button mat-button (click)="editingId.set(null)">Annuler</button>
            </div>
          } @else {
            <!-- Read-only view -->
            <p style="color:#aaa">{{ p.description || 'Pas de description.' }}</p>
            <pre style="background:#0d0d1a; padding:12px; border-radius:4px; font-size:0.8rem; white-space:pre-wrap">{{ p.template }}</pre>

            <div style="display:flex; gap:8px; margin-bottom:16px">
              <button mat-stroked-button (click)="startEdit(p)">
                <mat-icon>edit</mat-icon> Modifier
              </button>
              <button mat-stroked-button color="warn" (click)="delete(p)">
                <mat-icon>delete</mat-icon> Supprimer
              </button>
            </div>

            <!-- Test render -->
            <h4>Tester le rendu</h4>
            @for (v of p.variables; track v) {
              <mat-form-field style="margin-right:12px">
                <mat-label>{{ v }}</mat-label>
                <input matInput [(ngModel)]="testVars[p.id + '_' + v]">
              </mat-form-field>
            }
            <div style="margin:12px 0">
              <button mat-stroked-button (click)="renderPrompt(p)">Rendre</button>
            </div>
            @if (rendered()[p.id]) {
              <div style="background:#1a1a2e; padding:12px; border-radius:4px; font-family:monospace; font-size:0.85rem; white-space:pre-wrap">
                {{ rendered()[p.id] }}
              </div>
            }
          }
        </mat-expansion-panel>
      }

      @if (!prompts().length) {
        <div style="text-align:center; padding:48px; color:#666">
          <mat-icon style="font-size:48px">edit_note</mat-icon>
          <p>Aucun prompt. Créez-en un.</p>
        </div>
      }
    </div>
  `,
})
export class PromptsComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly snack = inject(MatSnackBar);

  prompts = signal<Prompt[]>([]);
  showCreate = signal(false);
  newName = '';
  newDesc = '';
  newVars = '';
  newTemplate = '';
  testVars: Record<string, string> = {};
  rendered = signal<Record<string, string>>({});
  readonly templatePlaceholder = 'Contexte:\n{{ context }}\n\nQuestion: {{ query }}\n\nRéponse:';

  editingId = signal<string | null>(null);
  editDesc = '';
  editVars = '';
  editTemplate = '';

  ngOnInit() { this.load(); }

  load() { this.api.getPrompts().subscribe(ps => this.prompts.set(ps)); }

  create() {
    this.api.createPrompt({
      name: this.newName,
      description: this.newDesc || undefined,
      template: this.newTemplate,
      variables: this.newVars.split(',').map(v => v.trim()).filter(Boolean),
    }).subscribe({
      next: () => {
        this.snack.open('Prompt créé ✓', '', { duration: 3000 });
        this.showCreate.set(false);
        this.load();
      },
      error: e => this.snack.open(`Erreur: ${e.error?.detail ?? e.message}`, '', { duration: 5000 }),
    });
  }

  startEdit(p: Prompt) {
    this.editDesc = p.description ?? '';
    this.editVars = p.variables.join(', ');
    this.editTemplate = p.template;
    this.editingId.set(p.id);
  }

  save(p: Prompt) {
    this.api.updatePrompt(p.id, {
      description: this.editDesc || undefined,
      template: this.editTemplate,
      variables: this.editVars.split(',').map(v => v.trim()).filter(Boolean),
    }).subscribe({
      next: () => {
        this.snack.open('Prompt mis à jour ✓', '', { duration: 3000 });
        this.editingId.set(null);
        this.load();
      },
      error: e => this.snack.open(`Erreur: ${e.error?.detail ?? e.message}`, '', { duration: 5000 }),
    });
  }

  delete(p: Prompt) {
    if (!confirm(`Supprimer le prompt "${p.name}" ?`)) return;
    this.api.deletePrompt(p.id).subscribe({
      next: () => {
        this.snack.open('Prompt supprimé', '', { duration: 3000 });
        this.load();
      },
      error: e => this.snack.open(`Erreur: ${e.error?.detail ?? e.message}`, '', { duration: 5000 }),
    });
  }

  renderPrompt(p: Prompt) {
    const vars: Record<string, string> = {};
    p.variables.forEach(v => { vars[v] = this.testVars[p.id + '_' + v] ?? ''; });
    this.api.renderPrompt(p.id, vars).subscribe(r => {
      this.rendered.set({ ...this.rendered(), [p.id]: r.rendered });
    });
  }
}
