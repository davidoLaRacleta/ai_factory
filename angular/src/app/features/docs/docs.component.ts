import { Component, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatChipsModule } from '@angular/material/chips';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { NODE_DOCS, NodeDoc } from './node-docs.data';

@Component({
  selector: 'app-docs',
  standalone: true,
  imports: [
    CommonModule, FormsModule,
    MatCardModule, MatIconModule, MatButtonModule,
    MatFormFieldModule, MatInputModule,
    MatExpansionModule, MatChipsModule, MatTabsModule, MatTooltipModule,
  ],
  template: `
    <div class="page-container">
      <!-- Header -->
      <div style="display:flex; align-items:center; gap:12px; margin-bottom:24px">
        <mat-icon style="color:#7c4dff; font-size:32px; width:32px; height:32px">menu_book</mat-icon>
        <div>
          <h1 style="margin:0">Documentation des noeuds</h1>
          <p style="margin:4px 0 0; color:#888; font-size:0.85rem">
            Référence complète de tous les types de noeuds disponibles dans l'éditeur de workflow.
          </p>
        </div>
        <span style="flex:1"></span>
        <mat-form-field style="width:260px" appearance="outline">
          <mat-label>Rechercher un noeud ou paramètre...</mat-label>
          <input matInput [(ngModel)]="search" (ngModelChange)="onSearch()">
          <mat-icon matSuffix>search</mat-icon>
        </mat-form-field>
      </div>

      <!-- Quick-nav chips -->
      <div style="display:flex; flex-wrap:wrap; gap:8px; margin-bottom:28px">
        @for (node of nodes; track node.type) {
          <a [href]="'#node-' + node.type" style="text-decoration:none">
            <span style="display:inline-flex; align-items:center; gap:6px; padding:4px 12px;
                         border-radius:20px; font-size:0.8rem; cursor:pointer; border:1px solid;
                         background:#1a1a2e; color:#e0e0e0"
              [style.border-color]="node.color">
              <mat-icon style="font-size:14px; width:14px; height:14px; line-height:14px"
                [style.color]="node.color">{{ node.icon }}</mat-icon>
              {{ node.type }}
            </span>
          </a>
        }
      </div>

      <!-- Node cards -->
      @for (node of filtered(); track node.type) {
        <div [id]="'node-' + node.type" style="margin-bottom:32px; scroll-margin-top:80px">
          <mat-card [style.border-left]="'4px solid ' + node.color">
            <mat-card-header style="padding-bottom:0">
              <div mat-card-avatar style="display:flex; align-items:center; justify-content:center;
                                          width:40px; height:40px; border-radius:8px"
                [style.background]="node.color + '22'">
                <mat-icon [style.color]="node.color">{{ node.icon }}</mat-icon>
              </div>
              <mat-card-title style="font-size:1.1rem; display:flex; align-items:center; gap:10px">
                <code style="background:#0d0d1a; padding:2px 10px; border-radius:4px; font-size:1rem"
                  [style.color]="node.color">{{ node.type }}</code>
                <span style="color:#aaa; font-size:0.85rem; font-weight:400">{{ node.tagline }}</span>
              </mat-card-title>
            </mat-card-header>

            <mat-card-content style="padding-top:12px">
              <p style="color:#ccc; margin:0 0 16px; line-height:1.6">{{ node.description }}</p>

              <mat-tab-group animationDuration="150ms">
                <mat-tab label="Paramètres">
                  <div style="padding-top:16px">
                    @if (node.params.length === 0) {
                      <p style="color:#666; font-style:italic">Aucun paramètre.</p>
                    }
                    @for (p of node.params; track p.name) {
                      <div style="border:1px solid #2a2a3e; border-radius:6px; padding:14px;
                                  margin-bottom:10px; background:#0d0d1a">
                        <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:6px">
                          <code style="color:#cdd6f4; font-size:0.9rem; font-weight:600">{{ p.name }}</code>
                          <span style="background:#1e1e3a; color:#aaa; font-size:0.72rem;
                                       padding:2px 8px; border-radius:12px">{{ p.type }}</span>
                          @if (p.required) {
                            <span style="background:#b71c1c22; color:#ef9a9a; font-size:0.72rem;
                                         padding:2px 8px; border-radius:12px; border:1px solid #b71c1c44">requis</span>
                          } @else {
                            <span style="background:#1b5e2022; color:#a5d6a7; font-size:0.72rem;
                                         padding:2px 8px; border-radius:12px; border:1px solid #1b5e2044">optionnel</span>
                          }
                          @if (p.default !== undefined) {
                            <span style="color:#666; font-size:0.75rem">
                              défaut&nbsp;: <code style="color:#888">{{ p.default }}</code>
                            </span>
                          }
                        </div>
                        <p style="color:#bbb; font-size:0.85rem; margin:0 0 6px; line-height:1.5">{{ p.description }}</p>
                        @if (p.values) {
                          <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:6px">
                            @for (v of p.values; track v) {
                              <code style="background:#1a1a2e; color:#ce93d8; font-size:0.75rem;
                                           padding:1px 8px; border-radius:4px; border:1px solid #333">{{ v }}</code>
                            }
                          </div>
                        }
                        @if (p.example) {
                          <div style="margin-top:8px">
                            <span style="color:#555; font-size:0.7rem; text-transform:uppercase; letter-spacing:.05em">Exemple</span>
                            <pre style="background:#060610; color:#a8cc8c; padding:8px 10px; border-radius:4px;
                                        font-size:0.75rem; margin:4px 0 0; white-space:pre-wrap; overflow:auto">{{ p.example }}</pre>
                          </div>
                        }
                      </div>
                    }
                  </div>
                </mat-tab>

                <mat-tab label="Exemple YAML">
                  <div style="padding-top:16px; position:relative">
                    <button mat-icon-button style="position:absolute; top:4px; right:4px; color:#888"
                      matTooltip="Copier" (click)="copy(node.yamlExample)">
                      <mat-icon style="font-size:16px">content_copy</mat-icon>
                    </button>
                    <pre style="background:#060610; color:#cdd6f4; padding:16px; border-radius:6px;
                                font-size:0.8rem; overflow:auto; white-space:pre; margin:0;
                                border:1px solid #2a2a3e">{{ node.yamlExample }}</pre>
                  </div>
                </mat-tab>
              </mat-tab-group>
            </mat-card-content>
          </mat-card>
        </div>
      }

      @if (filtered().length === 0) {
        <div style="text-align:center; padding:64px; color:#555">
          <mat-icon style="font-size:48px; width:48px; height:48px">search_off</mat-icon>
          <p>Aucun résultat pour "{{ search }}"</p>
        </div>
      }
    </div>
  `,
})
export class DocsComponent {
  nodes = NODE_DOCS;
  search = '';
  filtered = signal<NodeDoc[]>(NODE_DOCS);

  onSearch() {
    const q = this.search.toLowerCase().trim();
    if (!q) { this.filtered.set(NODE_DOCS); return; }
    this.filtered.set(
      NODE_DOCS.filter(n =>
        n.type.includes(q) ||
        n.tagline.toLowerCase().includes(q) ||
        n.description.toLowerCase().includes(q) ||
        n.params.some(p => p.name.includes(q) || p.description.toLowerCase().includes(q))
      )
    );
  }

  copy(text: string) {
    navigator.clipboard.writeText(text);
  }
}
