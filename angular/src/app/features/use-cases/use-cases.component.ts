import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { ReactiveFormsModule, FormBuilder, Validators } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatDialogModule, MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ApiService } from '../../core/api.service';
import { UseCase } from '../../core/models';

@Component({
  selector: 'app-use-cases',
  standalone: true,
  imports: [
    CommonModule, RouterLink, ReactiveFormsModule,
    MatCardModule, MatButtonModule, MatIconModule, MatDialogModule,
    MatFormFieldModule, MatInputModule, MatChipsModule, MatMenuModule,
    MatSnackBarModule, MatSelectModule, MatTooltipModule,
  ],
  template: `
    <div class="page-container">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:24px">
        <h1 style="margin:0">Use Cases</h1>
        <button mat-raised-button color="primary" (click)="showForm.set(!showForm())">
          <mat-icon>add</mat-icon> Nouveau
        </button>
      </div>

      <!-- Create form -->
      @if (showForm()) {
        <mat-card style="margin-bottom:24px">
          <mat-card-header><mat-card-title>Créer un Use Case</mat-card-title></mat-card-header>
          <mat-card-content>
            <form [formGroup]="form" (ngSubmit)="create()" style="display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:16px">
              <mat-form-field>
                <mat-label>Nom *</mat-label>
                <input matInput formControlName="name" placeholder="RAG Juridique">
              </mat-form-field>
              <mat-form-field>
                <mat-label>Client</mat-label>
                <input matInput formControlName="client" placeholder="Acme Corp">
              </mat-form-field>
              <mat-form-field>
                <mat-label>Projet</mat-label>
                <input matInput formControlName="project">
              </mat-form-field>
              <mat-form-field>
                <mat-label>Tags (virgule)</mat-label>
                <input matInput formControlName="tags" placeholder="rag, production">
              </mat-form-field>
              <mat-form-field style="grid-column:1/-1">
                <mat-label>Description</mat-label>
                <textarea matInput formControlName="description" rows="3"></textarea>
              </mat-form-field>
              <div style="grid-column:1/-1; display:flex; gap:8px">
                <button mat-raised-button color="primary" type="submit" [disabled]="form.invalid">
                  Créer
                </button>
                <button mat-button type="button" (click)="showForm.set(false)">Annuler</button>
              </div>
            </form>
          </mat-card-content>
        </mat-card>
      }

      <!-- Grid of cards -->
      <div class="card-grid">
        @for (uc of useCases(); track uc.id) {
          <mat-card>
            <mat-card-header>
              <mat-card-title>{{ uc.name }}</mat-card-title>
              <mat-card-subtitle>
                {{ uc.client || '—' }}
                @if (uc.project) { · {{ uc.project }} }
              </mat-card-subtitle>
              <div style="margin-left:auto">
                <button mat-icon-button [matMenuTriggerFor]="menu">
                  <mat-icon>more_vert</mat-icon>
                </button>
                <mat-menu #menu>
                  <a mat-menu-item [routerLink]="['/use-cases', uc.id, 'workflows']">
                    <mat-icon>account_tree</mat-icon> Workflows
                  </a>
                  <button mat-menu-item (click)="deleteUc(uc.id)">
                    <mat-icon color="warn">delete</mat-icon> Supprimer
                  </button>
                </mat-menu>
              </div>
            </mat-card-header>
            <mat-card-content>
              <p style="color:#aaa; min-height:40px">{{ uc.description || 'Pas de description.' }}</p>
              <div style="display:flex; gap:6px; flex-wrap:wrap">
                @for (tag of uc.tags; track tag) {
                  <span style="background:#333; padding:2px 8px; border-radius:12px; font-size:0.75rem">
                    {{ tag }}
                  </span>
                }
              </div>
            </mat-card-content>
            <mat-card-actions>
              <span [class]="'node-chip node-' + uc.status" style="margin-left:8px">
                {{ uc.status }}
              </span>
              <span style="flex:1"></span>
              <a mat-icon-button [routerLink]="['/use-cases', uc.id, 'workflows']"
                matTooltip="Workflows">
                <mat-icon>account_tree</mat-icon>
              </a>
              <span style="color:#666; font-size:0.75rem; margin-right:8px">{{ uc.created_at | slice:0:10 }}</span>
            </mat-card-actions>
          </mat-card>
        } @empty {
          <div style="grid-column:1/-1; text-align:center; padding:48px; color:#666">
            <mat-icon style="font-size:48px">folder_open</mat-icon>
            <p>Aucun use case. Créez-en un.</p>
          </div>
        }
      </div>
    </div>
  `,
})
export class UseCasesComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly fb = inject(FormBuilder);
  private readonly snack = inject(MatSnackBar);

  useCases = signal<UseCase[]>([]);
  showForm = signal(false);

  form = this.fb.group({
    name: ['', Validators.required],
    client: [''],
    project: [''],
    description: [''],
    tags: [''],
  });

  ngOnInit() { this.load(); }

  load() {
    this.api.getUseCases().subscribe(ucs => this.useCases.set(ucs));
  }

  create() {
    if (this.form.invalid) return;
    const v = this.form.value;
    this.api.createUseCase({
      name: v.name!,
      client: v.client || undefined,
      project: v.project || undefined,
      description: v.description || undefined,
      tags: v.tags ? v.tags.split(',').map(t => t.trim()).filter(Boolean) : [],
    }).subscribe({
      next: () => {
        this.snack.open('Use case créé ✓', '', { duration: 3000 });
        this.form.reset();
        this.showForm.set(false);
        this.load();
      },
      error: e => this.snack.open(`Erreur: ${e.message}`, '', { duration: 5000 }),
    });
  }

  deleteUc(id: string) {
    if (!confirm('Supprimer ce use case ?')) return;
    this.api.deleteUseCase(id).subscribe({
      next: () => { this.snack.open('Supprimé', '', { duration: 2000 }); this.load(); },
      error: e => this.snack.open(`Erreur: ${e.message}`, '', { duration: 5000 }),
    });
  }
}
