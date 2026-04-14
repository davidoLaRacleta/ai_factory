import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { interval, switchMap, takeWhile } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { Execution } from '../../core/models';

@Component({
  selector: 'app-executions',
  standalone: true,
  imports: [
    CommonModule, RouterLink, FormsModule,
    MatCardModule, MatButtonModule, MatIconModule, MatExpansionModule,
    MatFormFieldModule, MatInputModule, MatProgressBarModule, MatSnackBarModule,
  ],
  template: `
    <div class="page-container">
      <div style="display:flex; align-items:center; gap:12px; margin-bottom:24px">
        <button mat-icon-button [routerLink]="['/use-cases', ucId, 'workflows']">
          <mat-icon>arrow_back</mat-icon>
        </button>
        <h1 style="margin:0">Exécutions</h1>
      </div>

      <!-- Run panel -->
      <mat-card style="margin-bottom:24px">
        <mat-card-header><mat-card-title>Lancer une exécution</mat-card-title></mat-card-header>
        <mat-card-content>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:12px">
            <mat-form-field style="grid-column:1/-1">
              <mat-label>query</mat-label>
              <textarea matInput [(ngModel)]="query" rows="3"
                placeholder="Votre question..."></textarea>
            </mat-form-field>
            <mat-form-field style="grid-column:1/-1">
              <mat-label>Inputs supplémentaires (JSON)</mat-label>
              <textarea matInput [(ngModel)]="extraInputs" rows="2"
                placeholder='{"language": "fr"}'></textarea>
            </mat-form-field>
          </div>
          @if (isRunning()) {
            <mat-progress-bar mode="indeterminate" style="margin:8px 0"></mat-progress-bar>
            <p style="color:#aaa">Exécution en cours...</p>
          }
        </mat-card-content>
        <mat-card-actions>
          <button mat-raised-button color="primary" (click)="run()" [disabled]="isRunning() || !query">
            <mat-icon>play_arrow</mat-icon> Exécuter
          </button>
        </mat-card-actions>
      </mat-card>

      <!-- Latest result -->
      @if (latestExecution()) {
        <mat-card [style]="'margin-bottom:24px; border-left:4px solid ' + statusColor(latestExecution()!.status)">
          <mat-card-header>
            <mat-card-title>
              {{ statusIcon(latestExecution()!.status) }} Dernière exécution — {{ latestExecution()!.status }}
            </mat-card-title>
          </mat-card-header>
          <mat-card-content>
            <div style="display:grid; grid-template-columns:repeat(4,1fr); gap:16px; margin:12px 0">
              <div>
                <div style="color:#888; font-size:0.75rem">Tokens IN</div>
                <div style="font-size:1.5rem">{{ latestExecution()!.total_input_tokens | number }}</div>
              </div>
              <div>
                <div style="color:#888; font-size:0.75rem">Tokens OUT</div>
                <div style="font-size:1.5rem">{{ latestExecution()!.total_output_tokens | number }}</div>
              </div>
              <div>
                <div style="color:#888; font-size:0.75rem">Coût</div>
                <div style="font-size:1.5rem">{{ '$' + (latestExecution()!.total_cost_usd | number:'1.5-5') }}</div>
              </div>
              <div>
                <div style="color:#888; font-size:0.75rem">Durée</div>
                <div style="font-size:1.5rem">{{ latestExecution()!.duration_ms || '—' }} ms</div>
              </div>
            </div>

            <!-- Node logs -->
            <h3>Logs par noeud</h3>
            @for (log of latestExecution()!.node_logs; track log.id) {
              <mat-expansion-panel>
                <mat-expansion-panel-header>
                  <mat-panel-title>
                    {{ statusIcon(log.status) }} {{ log.node_id }}
                  </mat-panel-title>
                  <mat-panel-description>
                    {{ log.node_type }} · {{ log.input_tokens + log.output_tokens }} tokens ·
                    {{ log.duration_ms }}ms
                  </mat-panel-description>
                </mat-expansion-panel-header>
                @if (log.error) {
                  <p style="color:#ef5350">{{ log.error }}</p>
                }
                @if (log.outputs) {
                  <pre style="background:#0d0d1a; padding:12px; border-radius:4px; font-size:0.8rem; white-space:pre-wrap; overflow:auto">{{
                    log.outputs | json
                  }}</pre>
                }
              </mat-expansion-panel>
            }
          </mat-card-content>
        </mat-card>
      }

      <!-- History -->
      <h2>Historique</h2>
      @for (ex of executions(); track ex.id) {
        <div style="display:flex; align-items:center; padding:12px; border-bottom:1px solid #222; gap:12px">
          <span>{{ statusIcon(ex.status) }}</span>
          <code style="color:#888; font-size:0.75rem">{{ ex.id | slice:0:8 }}...</code>
          <span [class]="'status-chip ' + ex.status" style="padding:2px 8px; border-radius:12px; font-size:0.75rem">
            {{ ex.status }}
          </span>
          <span style="flex:1"></span>
          <span style="color:#666; font-size:0.8rem">
            {{ ex.total_input_tokens + ex.total_output_tokens | number }} tokens ·
            {{ '$' + (ex.total_cost_usd | number:'1.5-5') }}
          </span>
          <span style="color:#555; font-size:0.75rem">{{ ex.created_at | slice:0:19 }}</span>
        </div>
      }
    </div>
  `,
})
export class ExecutionsComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly snack = inject(MatSnackBar);

  ucId = '';
  wfId = '';
  query = '';
  extraInputs = '{}';
  executions = signal<Execution[]>([]);
  latestExecution = signal<Execution | null>(null);
  isRunning = signal(false);

  ngOnInit() {
    this.ucId = this.route.snapshot.paramMap.get('ucId')!;
    this.wfId = this.route.snapshot.paramMap.get('wfId')!;
    this.loadHistory();
  }

  loadHistory() {
    this.api.getExecutions(this.ucId, this.wfId).subscribe(exs => this.executions.set(exs));
  }

  run() {
    let extra: Record<string, unknown> = {};
    try { extra = JSON.parse(this.extraInputs || '{}'); } catch { /* ignore */ }

    this.isRunning.set(true);
    this.api.runWorkflow(this.ucId, this.wfId, { query: this.query, ...extra }).subscribe({
      next: exec => {
        // Poll until done
        interval(2000).pipe(
          switchMap(() => this.api.getExecution(this.ucId, this.wfId, exec.id)),
          takeWhile(e => e.status === 'pending' || e.status === 'running', true),
        ).subscribe({
          next: e => {
            this.latestExecution.set(e);
            if (e.status !== 'pending' && e.status !== 'running') {
              this.isRunning.set(false);
              this.loadHistory();
            }
          },
          error: () => this.isRunning.set(false),
        });
      },
      error: e => {
        this.isRunning.set(false);
        this.snack.open(`Erreur: ${e.error?.detail ?? e.message}`, '', { duration: 5000 });
      },
    });
  }

  statusIcon(status: string): string {
    return { success: '✅', failed: '❌', running: '⏳', pending: '🔵', skipped: '⏭️', cancelled: '🚫' }[status] ?? '❓';
  }

  statusColor(status: string): string {
    return { success: '#4caf50', failed: '#f44336', running: '#2196f3', pending: '#9e9e9e' }[status] ?? '#9e9e9e';
  }
}
