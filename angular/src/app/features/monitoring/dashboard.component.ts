import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { MonitoringDashboard } from '../../core/models';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [
    CommonModule, RouterLink, FormsModule,
    MatCardModule, MatIconModule, MatSelectModule, MatButtonModule,
  ],
  template: `
    <div class="page-container">
      <div style="display:flex; align-items:center; margin-bottom:24px; gap:16px">
        <h1 style="margin:0">Monitoring & Coûts</h1>
        <span style="flex:1"></span>
        <mat-form-field style="width:160px">
          <mat-label>Période</mat-label>
          <mat-select [(ngModel)]="period" (ngModelChange)="load()">
            <mat-option [value]="7">7 jours</mat-option>
            <mat-option [value]="14">14 jours</mat-option>
            <mat-option [value]="30">30 jours</mat-option>
            <mat-option [value]="90">90 jours</mat-option>
          </mat-select>
        </mat-form-field>
      </div>

      @if (data()) {
        <!-- KPI row -->
        <div style="display:grid; grid-template-columns:repeat(5,1fr); gap:16px; margin-bottom:24px">
          <mat-card class="stat-card">
            <mat-card-header><mat-card-subtitle>Exécutions</mat-card-subtitle></mat-card-header>
            <mat-card-content>{{ data()!.total_executions | number }}</mat-card-content>
          </mat-card>
          <mat-card class="stat-card">
            <mat-card-header><mat-card-subtitle>Réussies</mat-card-subtitle></mat-card-header>
            <mat-card-content style="color:#4caf50">{{ data()!.successful_executions | number }}</mat-card-content>
          </mat-card>
          <mat-card class="stat-card">
            <mat-card-header><mat-card-subtitle>Échouées</mat-card-subtitle></mat-card-header>
            <mat-card-content style="color:#f44336">{{ data()!.failed_executions | number }}</mat-card-content>
          </mat-card>
          <mat-card class="stat-card">
            <mat-card-header><mat-card-subtitle>Tokens totaux</mat-card-subtitle></mat-card-header>
            <mat-card-content>{{ (data()!.total_input_tokens + data()!.total_output_tokens) | number }}</mat-card-content>
          </mat-card>
          <mat-card class="stat-card">
            <mat-card-header><mat-card-subtitle>Coût total</mat-card-subtitle></mat-card-header>
            <mat-card-content style="color:#7c4dff">{{ '$' + (data()!.total_cost_usd | number:'1.4-4') }}</mat-card-content>
          </mat-card>
        </div>

        <!-- Daily costs bar chart (CSS-only) -->
        <mat-card style="margin-bottom:24px">
          <mat-card-header><mat-card-title>Coût quotidien (USD)</mat-card-title></mat-card-header>
          <mat-card-content>
            @if (data()!.daily_costs.length) {
              <div style="display:flex; align-items:flex-end; gap:4px; height:120px; padding:8px 0">
                @for (d of data()!.daily_costs; track d.date) {
                  <div style="flex:1; display:flex; flex-direction:column; align-items:center; height:100%">
                    <div style="flex:1; display:flex; align-items:flex-end; width:100%">
                      <div
                        [style.height.%]="(d.cost_usd / maxDailyCost()) * 100"
                        style="width:100%; background:#7c4dff; border-radius:2px 2px 0 0; min-height:2px"
                        [title]="d.date + ': $' + d.cost_usd.toFixed(4)">
                      </div>
                    </div>
                    <div style="font-size:0.6rem; color:#555; margin-top:4px; writing-mode:vertical-lr; transform:rotate(180deg)">
                      {{ d.date | slice:5 }}
                    </div>
                  </div>
                }
              </div>
            } @else {
              <p style="color:#666; text-align:center; padding:32px">Pas de données</p>
            }
          </mat-card-content>
        </mat-card>

        <!-- By use case table -->
        <mat-card>
          <mat-card-header><mat-card-title>Par Use Case</mat-card-title></mat-card-header>
          <mat-card-content>
            <table style="width:100%; border-collapse:collapse; margin-top:12px">
              <thead>
                <tr style="border-bottom:1px solid #333">
                  <th style="text-align:left; padding:8px; color:#888">Use Case</th>
                  <th style="text-align:right; padding:8px; color:#888">Exécutions</th>
                  <th style="text-align:right; padding:8px; color:#888">Tokens IN</th>
                  <th style="text-align:right; padding:8px; color:#888">Tokens OUT</th>
                  <th style="text-align:right; padding:8px; color:#888">Coût</th>
                </tr>
              </thead>
              <tbody>
                @for (uc of data()!.by_use_case; track uc.use_case_id) {
                  <tr style="border-bottom:1px solid #1a1a1a">
                    <td style="padding:10px 8px">{{ uc.use_case_name }}</td>
                    <td style="padding:10px 8px; text-align:right">{{ uc.total_executions | number }}</td>
                    <td style="padding:10px 8px; text-align:right; color:#888">{{ uc.total_input_tokens | number }}</td>
                    <td style="padding:10px 8px; text-align:right; color:#888">{{ uc.total_output_tokens | number }}</td>
                    <td style="padding:10px 8px; text-align:right; color:#7c4dff; font-weight:500">
                      {{ '$' + (uc.total_cost_usd | number:'1.4-4') }}
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </mat-card-content>
        </mat-card>
      } @else {
        <p style="color:#666; text-align:center; padding:64px">Chargement...</p>
      }
    </div>
  `,
})
export class DashboardComponent implements OnInit {
  private readonly api = inject(ApiService);
  data = signal<MonitoringDashboard | null>(null);
  period = 30;

  maxDailyCost() {
    const costs = this.data()?.daily_costs ?? [];
    return Math.max(...costs.map(d => d.cost_usd), 0.0001);
  }

  ngOnInit() { this.load(); }

  load() {
    this.api.getDashboard(this.period).subscribe(d => this.data.set(d));
  }
}
