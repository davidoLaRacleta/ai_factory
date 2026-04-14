/**
 * WorkflowEditorComponent
 * ───────────────────────
 * Full-featured visual editor for a single GenAI workflow.
 *
 * Layout (two-column):
 *   Left  — Node palette (add nodes) + YAML source editor (bidirectional sync)
 *   Right — SVG graph canvas (pan, zoom, drag nodes, draw/delete edges)
 *
 * Side panel (slide-in from right):
 *   Opens when a node is clicked. Shows editable config fields derived from
 *   NODE_DOCS, plus a delete button. Closing or switching nodes triggers a
 *   slide-out / slide-in animation.
 *
 * Key interactions:
 *   • Click node          → open side panel with that node's config
 *   • Drag node           → reposition; position persisted in definition + YAML
 *   • Click output port   → start drawing an edge; click target node to confirm
 *   • Click edge midpoint → delete that edge
 *   • YAML "Refresh"      → parse YAML → rebuild graph
 *   • Graph changes       → auto-sync back to YAML (syncYaml)
 *   • Save                → PATCH workflow via API (yaml_source + definition)
 */

import {
  Component, OnInit, inject, signal, computed, ElementRef, ViewChild
} from '@angular/core';
import { trigger, transition, style, animate } from '@angular/animations';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ReactiveFormsModule } from '@angular/forms';
import { FormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import * as jsyaml from 'js-yaml';
import { ApiService } from '../../core/api.service';
import { Workflow, WorkflowNode } from '../../core/models';
import { NodeDocDialogComponent } from '../docs/node-doc-dialog.component';
import { NODE_DOCS } from '../docs/node-docs.data';

/**
 * Visual metadata for each supported node type.
 * Used to colour the node box and render the Material icon inside it.
 * Must stay in sync with the backend node registry.
 */
const NODE_TYPES = [
  { type: 'input',           color: '#4CAF50', icon: 'input' },
  { type: 'output',          color: '#2196F3', icon: 'output' },
  { type: 'llm',             color: '#9C27B0', icon: 'psychology' },
  { type: 'retriever',       color: '#FF9800', icon: 'search' },
  { type: 'query_expansion', color: '#00BCD4', icon: 'expand' },
  { type: 'reranker',        color: '#795548', icon: 'sort' },
  { type: 'prompt',          color: '#607D8B', icon: 'edit_note' },
  { type: 'transform',       color: '#009688', icon: 'transform' },
  { type: 'http',            color: '#F44336', icon: 'http' },
  { type: 'condition',       color: '#FFC107', icon: 'call_split' },
] as const;



@Component({
  selector: 'app-workflow-editor',
  standalone: true,
  imports: [
    CommonModule, RouterLink, ReactiveFormsModule, FormsModule,
    MatCardModule, MatButtonModule, MatIconModule, MatTabsModule,
    MatFormFieldModule, MatInputModule, MatSnackBarModule, MatSelectModule,
    MatTooltipModule, MatExpansionModule, MatChipsModule, MatDialogModule,
  ],
  animations: [
    trigger('slidePanel', [
      transition(':enter', [
        style({ transform: 'translateX(100%)', opacity: 0 }),
        animate('200ms ease-out', style({ transform: 'translateX(0)', opacity: 1 })),
      ]),
      transition(':leave', [
        animate('180ms ease-in', style({ transform: 'translateX(100%)', opacity: 0 })),
      ]),
    ]),
  ],
  template: `
    <div class="page-container">
      <!-- Header -->
      <div style="display:flex; align-items:center; gap:12px; margin-bottom:20px; flex-wrap:wrap">
        <button mat-icon-button [routerLink]="['/use-cases', ucId, 'workflows']" style="color:#fff">
          <mat-icon>arrow_back</mat-icon>
        </button>

        @if (editingMeta()) {
          <!-- Inline edit form -->
          <div style="display:flex; align-items:center; gap:8px; flex:1; min-width:0">
            <mat-form-field style="flex:1; max-width:260px; --mdc-outlined-text-field-outline-color:#fff;
                --mdc-outlined-text-field-hover-outline-color:#fff;
                --mdc-outlined-text-field-focus-outline-color:#fff"
              appearance="outline" subscriptSizing="dynamic">
              <mat-label style="color:#aaa">Nom</mat-label>
              <input matInput [(ngModel)]="editName" style="color:#fff"
                (keydown.enter)="confirmMeta()" (keydown.escape)="editingMeta.set(false)">
            </mat-form-field>
            <mat-form-field style="flex:1; max-width:340px; --mdc-outlined-text-field-outline-color:#fff;
                --mdc-outlined-text-field-hover-outline-color:#fff;
                --mdc-outlined-text-field-focus-outline-color:#fff"
              appearance="outline" subscriptSizing="dynamic">
              <mat-label style="color:#aaa">Description</mat-label>
              <input matInput [(ngModel)]="editDesc" style="color:#fff"
                (keydown.enter)="confirmMeta()" (keydown.escape)="editingMeta.set(false)">
            </mat-form-field>
            <button mat-icon-button (click)="confirmMeta()" matTooltip="Confirmer" style="color:#4caf50">
              <mat-icon>check</mat-icon>
            </button>
            <button mat-icon-button (click)="editingMeta.set(false)" matTooltip="Annuler" style="color:#aaa">
              <mat-icon>close</mat-icon>
            </button>
          </div>
        } @else {
          <!-- Read-only title -->
          <div style="display:flex; align-items:baseline; gap:8px; flex:1; min-width:0; overflow:hidden">
            <h1 style="margin:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis">
              {{ workflow()?.name || 'Workflow Editor' }}
            </h1>
            @if (workflow()?.description) {
              <span style="color:#888; font-size:0.85rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis">
                {{ workflow()!.description }}
              </span>
            }
            <button mat-icon-button (click)="startEditMeta()" matTooltip="Modifier le nom / la description"
              style="color:#fff; flex-shrink:0">
              <mat-icon style="font-size:18px; width:18px; height:18px">edit</mat-icon>
            </button>
          </div>
        }

        <a mat-icon-button href="/docs" target="_blank" rel="noopener"
          matTooltip="Documentation des noeuds" style="color:#aaa">
          <mat-icon>menu_book</mat-icon>
        </a>
        <button mat-stroked-button (click)="saveYaml()" style="color:#e0e0e0; border-color:#e0e0e0">
          <mat-icon>save</mat-icon> Sauvegarder
        </button>
        <button mat-raised-button color="primary" [routerLink]="['/use-cases', ucId, 'workflows', wfId, 'executions']">
          <mat-icon>play_arrow</mat-icon> Exécuter
        </button>
      </div>

      <!-- Editor -->
      <div style="display:grid; grid-template-columns:1fr 1.6fr; gap:16px; height:calc(100vh - 180px)">

        <!-- Left: YAML editor + node palette -->
        <div style="display:flex; flex-direction:column; gap:12px; overflow:hidden">

          <!-- Node palette -->
          <mat-card style="flex-shrink:0">
            <mat-card-header><mat-card-title style="font-size:0.9rem">Palette de noeuds</mat-card-title></mat-card-header>
            <mat-card-content>
              <div style="display:flex; flex-wrap:wrap; gap:6px; margin-top:8px">
                @for (nt of nodeTypes; track nt.type) {
                  <button mat-stroked-button (click)="addNode(nt.type)"
                    [style.border-color]="nt.color"
                    [style.color]="nt.color"
                    style="font-size:0.7rem; padding:0 8px; height:28px">
                    <mat-icon style="font-size:14px; height:14px; width:14px; margin-right:4px">{{ nt.icon }}</mat-icon>
                    {{ nt.type }}
                  </button>
                }
              </div>
            </mat-card-content>
          </mat-card>

          <!-- YAML editor -->
          <mat-card style="flex:1; overflow:hidden; display:flex; flex-direction:column">
            <mat-card-header>
              <mat-card-title style="font-size:0.9rem">Définition YAML</mat-card-title>
              <span style="flex:1"></span>
              <button mat-stroked-button style="color:#e0e0e0; border-color:#555; font-size:0.8rem"
                (click)="refreshGraph()" matTooltip="Mettre à jour le graphique">
                <mat-icon style="font-size:16px; height:16px; width:16px">refresh</mat-icon>
                Rafraîchir
              </button>
            </mat-card-header>
            <mat-card-content style="flex:1; overflow:hidden; display:flex; flex-direction:column">
              <textarea
                [(ngModel)]="yamlSource"
                [style.border-color]="yamlError() ? '#f44336' : '#333'"
                style="flex:1; background:#1e1e2e; color:#cdd6f4; border:1px solid;
                       font-family:monospace; font-size:0.8rem; padding:12px;
                       resize:none; outline:none; border-radius:4px; width:100%;"
                spellcheck="false"
              ></textarea>
              @if (yamlError()) {
                <div style="color:#f44336; font-size:0.75rem; padding:6px 4px; font-family:monospace">
                  {{ yamlError() }}
                </div>
              }
            </mat-card-content>
          </mat-card>
        </div>

        <!-- Right: SVG graph canvas -->
        <mat-card style="overflow:hidden; display:flex; flex-direction:column">
          <mat-card-header>
            <mat-card-title style="font-size:0.9rem">Graph du workflow</mat-card-title>
            <span style="flex:1"></span>
            <button mat-icon-button matTooltip="Recentrer" (click)="resetView()">
              <mat-icon>center_focus_strong</mat-icon>
            </button>
          </mat-card-header>
          <mat-card-content style="flex:1; overflow:hidden; padding:0">
            <svg #svgCanvas width="100%" height="100%"
              style="background:#0d0d1a; cursor:grab"
              (mousedown)="onSvgMouseDown($event)"
              (mousemove)="onSvgMouseMove($event)"
              (mouseup)="onSvgMouseUp($event)">

              <defs>
                <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                  <path d="M0,0 L0,6 L8,3 z" fill="#666"/>
                </marker>
                <marker id="arrow-pending" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                  <path d="M0,0 L0,6 L8,3 z" fill="#7c4dff"/>
                </marker>
              </defs>

              <g [attr.transform]="'translate(' + panX + ',' + panY + ') scale(' + zoom + ')'">
                <!-- Edges -->
                @for (edge of graphEdges(); track edge.key) {
                  <g style="cursor:pointer" (click)="deleteEdge(edge.from, edge.to)">
                    <path [attr.d]="edge.path" fill="none" stroke="#555" stroke-width="2"
                      marker-end="url(#arrow)"/>
                    <!-- Wider invisible hit area -->
                    <path [attr.d]="edge.path" fill="none" stroke="transparent" stroke-width="12"/>
                    @if (edge.label) {
                      <text [attr.x]="edge.midX" [attr.y]="edge.midY - 6"
                        fill="#888" font-size="10" text-anchor="middle">{{ edge.label }}</text>
                    }
                    <!-- Delete hint on hover -->
                    <circle [attr.cx]="edge.midX" [attr.cy]="edge.midY" r="7"
                      fill="#1a1a2e" stroke="#f44336" stroke-width="1.5" opacity="0.85"/>
                    <text [attr.x]="edge.midX" [attr.y]="edge.midY + 4"
                      text-anchor="middle" fill="#f44336" font-size="10" font-weight="bold">×</text>
                  </g>
                }

                <!-- Pending connection line -->
                @if (pendingLine()) {
                  <line
                    [attr.x1]="pendingLine()!.x1" [attr.y1]="pendingLine()!.y1"
                    [attr.x2]="pendingLine()!.x2" [attr.y2]="pendingLine()!.y2"
                    stroke="#7c4dff" stroke-width="2" stroke-dasharray="6,3"
                    marker-end="url(#arrow-pending)" pointer-events="none"/>
                }

                <!-- Nodes -->
                @for (node of graphNodes(); track node.id) {
                  <g [attr.transform]="'translate(' + node.x + ',' + node.y + ')'"
                    [style.cursor]="connectingFrom() ? 'crosshair' : 'pointer'"
                    (mousedown)="startDrag($event, node.id)"
                    (click)="selectNode(node.id)">

                    <!-- Shadow -->
                    <rect x="-62" y="-22" width="124" height="54" rx="8"
                      fill="#000" opacity="0.3" transform="translate(2,2)"/>

                    <!-- Node box -->
                    <rect x="-62" y="-22" width="124" height="54" rx="8"
                      [attr.fill]="node.color"
                      [attr.stroke]="selectedNodeId() === node.id ? '#fff' : connectingFrom() === node.id ? '#7c4dff' : 'transparent'"
                      stroke-width="2"/>

                    <!-- Icon area -->
                    <rect x="-62" y="-22" width="28" height="54" rx="8" fill="rgba(0,0,0,0.25)"/>
                    <text x="-48" y="7" text-anchor="middle" fill="white"
                      font-family="Material Icons" font-size="16">{{ node.icon }}</text>

                    <!-- Label -->
                    <text x="18" y="-4" text-anchor="middle" fill="white"
                      font-size="11" font-weight="600">{{ node.label | slice:0:12 }}</text>
                    <text x="18" y="12" text-anchor="middle" fill="rgba(255,255,255,0.7)"
                      font-size="9">{{ node.type }}</text>

                    <!-- Condition indicator -->
                    @if (node.hasConditions) {
                      <circle cx="58" cy="-18" r="7" fill="#FFC107"/>
                      <text x="58" y="-14" text-anchor="middle" fill="#000"
                        font-size="10" font-weight="bold">!</text>
                    }

                    <!-- Output port -->
                    <circle cx="0" cy="33" r="6"
                      [attr.fill]="connectingFrom() === node.id ? '#7c4dff' : '#fff'"
                      opacity="0.9" style="cursor:crosshair"
                      (click)="startConnect($event, node.id)"/>
                  </g>
                }
              </g>
            </svg>
          </mat-card-content>
        </mat-card>
      </div>

      <!-- Node config panel (slide-in) -->
      @if (selectedNodeId() && selectedNodeDef()) {
        <div @slidePanel style="position:fixed; right:0; top:64px; bottom:0; width:340px;
                    background:#1a1a2e; border-left:1px solid #333; padding:16px 16px 0;
                    overflow-y:auto; z-index:100; color:#e0e0e0">

          <!-- Header -->
          <div style="display:flex; align-items:center; margin-bottom:10px">
            <h3 style="margin:0; flex:1; color:#fff; font-size:1rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis">
              {{ selectedNodeDef()!.label || selectedNodeId() }}
            </h3>
            <button mat-icon-button (click)="selectedNodeId.set(null)" style="color:#aaa">
              <mat-icon>close</mat-icon>
            </button>
          </div>

          <!-- Type badge + Docs button -->
          <div style="display:flex; align-items:center; gap:8px; margin-bottom:16px">
            <span style="background:#0d0d1a; color:#ce93d8; font-size:0.75rem; padding:2px 10px;
                         border-radius:4px; font-family:monospace">{{ selectedNodeDef()!.type }}</span>
            <span style="flex:1"></span>
            <button mat-stroked-button style="font-size:0.72rem; height:26px; color:#7c4dff;
                    border-color:#7c4dff; padding:0 8px; line-height:26px"
              (click)="openNodeDocs(selectedNodeDef()!.type)"
              matTooltip="Documentation de ce noeud">
              <mat-icon style="font-size:13px; width:13px; height:13px; margin-right:3px; vertical-align:middle">menu_book</mat-icon>
              Docs
            </button>
          </div>

          <!-- Label -->
          <div style="font-size:0.7rem; color:#aaa; text-transform:uppercase; letter-spacing:.06em; margin-bottom:4px">Label</div>
          <input [ngModel]="nodeLabel()" (ngModelChange)="nodeLabel.set($event)" placeholder="Nom affiché sur le noeud"
            style="width:100%; box-sizing:border-box; background:#0d0d1a; color:#fff;
                   border:1px solid #444; border-radius:4px; padding:7px 10px;
                   font-size:0.82rem; outline:none; margin-bottom:14px">

          <!-- Documented params -->
          @if (nodeDocs()?.params?.length) {
            <div style="font-size:0.7rem; color:#aaa; text-transform:uppercase; letter-spacing:.06em; margin-bottom:8px">
              Paramètres
            </div>
            @for (p of nodeDocs()!.params; track p.name) {
              <div style="margin-bottom:12px">
                <!-- Param name row -->
                <div style="display:flex; align-items:center; gap:4px; margin-bottom:3px">
                  <span style="color:#cdd6f4; font-size:0.78rem; font-weight:500; font-family:monospace">{{ p.name }}</span>
                  @if (p.required) {
                    <span style="color:#ef9a9a; font-size:0.7rem" matTooltip="Requis">*</span>
                  }
                  <span style="flex:1"></span>
                  <span style="color:#555; font-size:0.67rem">{{ p.type }}</span>
                  <mat-icon style="font-size:13px; width:13px; height:13px; color:#555; cursor:help; flex-shrink:0"
                    [matTooltip]="p.description + (p.default !== undefined ? ' (défaut : ' + p.default + ')' : '')">
                    info_outline
                  </mat-icon>
                </div>

                <!-- Enum or Boolean → native select -->
                @if (p.values || p.type === 'boolean') {
                  <select [ngModel]="nodeConfigStr()[p.name]" (ngModelChange)="setNodeConfigField(p.name, $event)"
                    style="width:100%; box-sizing:border-box; background:#0d0d1a; color:#fff;
                           border:1px solid #444; border-radius:4px; padding:7px 10px;
                           font-size:0.82rem; outline:none; cursor:pointer">
                    <option value="">— non défini —</option>
                    @if (p.values) {
                      @for (v of p.values; track v) { <option [value]="v">{{ v }}</option> }
                    } @else {
                      <option value="true">true</option>
                      <option value="false">false</option>
                    }
                  </select>

                <!-- Object or Jinja2 → textarea -->
                } @else if (p.type === 'object' || p.type.includes('Jinja2')) {
                  <textarea [ngModel]="nodeConfigStr()[p.name]" (ngModelChange)="setNodeConfigField(p.name, $event)"
                    [placeholder]="p.example ?? p.default ?? ''"
                    rows="3"
                    style="width:100%; box-sizing:border-box; background:#0d0d1a; color:#cdd6f4;
                           border:1px solid #444; border-radius:4px; padding:7px 10px;
                           font-family:monospace; font-size:0.75rem; resize:vertical; outline:none"></textarea>

                <!-- Number -->
                } @else if (p.type === 'integer' || p.type === 'float') {
                  <input type="number" [ngModel]="nodeConfigStr()[p.name]" (ngModelChange)="setNodeConfigField(p.name, $event)"
                    [placeholder]="p.default ?? ''"
                    style="width:100%; box-sizing:border-box; background:#0d0d1a; color:#fff;
                           border:1px solid #444; border-radius:4px; padding:7px 10px;
                           font-size:0.82rem; outline:none">

                <!-- Plain string -->
                } @else {
                  <input [ngModel]="nodeConfigStr()[p.name]" (ngModelChange)="setNodeConfigField(p.name, $event)"
                    [placeholder]="p.example ?? p.default ?? ''"
                    style="width:100%; box-sizing:border-box; background:#0d0d1a; color:#fff;
                           border:1px solid #444; border-radius:4px; padding:7px 10px;
                           font-size:0.82rem; outline:none">
                }
              </div>
            }
          }

          <!-- Dependencies (read-only) -->
          @if (selectedNodeDef()!.depends_on.length) {
            <div style="font-size:0.7rem; color:#aaa; text-transform:uppercase; letter-spacing:.06em; margin:14px 0 8px">
              Dépendances
            </div>
            @for (dep of selectedNodeDef()!.depends_on; track dep.node_id) {
              <mat-expansion-panel style="background:#0d0d1a; margin-bottom:4px">
                <mat-expansion-panel-header>
                  <mat-panel-title style="color:#e0e0e0; font-size:0.85rem">{{ dep.node_id }}</mat-panel-title>
                  <mat-panel-description style="color:#aaa; font-size:0.78rem">{{ dep.condition_logic }}</mat-panel-description>
                </mat-expansion-panel-header>
                @for (cond of dep.conditions; track cond.field) {
                  <div style="background:#1a1a2e; padding:8px; border-radius:4px; margin:4px 0; font-size:0.78rem">
                    <code style="color:#cdd6f4">{{ cond.field }} {{ cond.operator }} {{ cond.value }}</code>
                  </div>
                }
              </mat-expansion-panel>
            }
          }

          <!-- Sticky action buttons -->
          <div style="position:sticky; bottom:0; background:#1a1a2e; padding:12px 0;
                      margin-top:16px; border-top:1px solid #2a2a3e; display:flex; gap:8px">
            <button mat-raised-button style="flex:1; background:#7c4dff; color:#fff" (click)="applyNodeConfig()">
              Appliquer
            </button>
            <button mat-stroked-button color="warn" (click)="deleteNode(selectedNodeId()!)"
              matTooltip="Supprimer ce noeud" style="min-width:40px; padding:0 12px">
              🗑
            </button>
          </div>
        </div>
      }
    </div>
  `,
})
export class WorkflowEditorComponent implements OnInit {

  // ── Services ──────────────────────────────────────────────────────────────

  private readonly api    = inject(ApiService);
  private readonly route  = inject(ActivatedRoute);
  private readonly snack  = inject(MatSnackBar);
  private readonly dialog = inject(MatDialog);

  constructor() {}

  // ── Template ref ──────────────────────────────────────────────────────────

  /** Reference to the SVG element used to compute mouse coordinates. */
  @ViewChild('svgCanvas') svgCanvas!: ElementRef<SVGElement>;

  // ── Route params & workflow state ─────────────────────────────────────────

  ucId = '';
  wfId = '';

  /** The full workflow object loaded from the API. Drives all computed signals. */
  workflow = signal<Workflow | null>(null);

  /** Raw YAML string displayed in the left editor panel. Kept in sync with
   *  `workflow.definition` via `syncYaml()` (graph → YAML) and `refreshGraph()`
   *  (YAML → graph). */
  yamlSource = '';

  /** Non-null when the current YAML content fails to parse. Shown as an error
   *  banner below the YAML textarea. */
  yamlError = signal<string | null>(null);

  /** ID of the node whose config panel is currently open (null = panel closed). */
  selectedNodeId = signal<string | null>(null);

  /** Static palette list rendered in the node-type toolbar. */
  nodeTypes = NODE_TYPES;

  // ── Pan & zoom ────────────────────────────────────────────────────────────

  /** Current SVG viewport translation applied via a <g transform="translate…"> */
  panX = 40;
  panY = 40;

  /** Current SVG viewport scale. Zoom in/out is not yet exposed in the UI but
   *  the value is used for coordinate conversions during drag. */
  zoom = 1;

  private isPanning = false;
  private panStart  = { x: 0, y: 0 };

  // ── Node drag ─────────────────────────────────────────────────────────────

  /** ID of the node currently being dragged, or null when idle. */
  private draggingNodeId: string | null = null;

  /** Mouse offset relative to the node centre at drag-start.
   *  Used to compute the new position on every mousemove. */
  private dragStart = { x: 0, y: 0 };

  /** In-memory position overrides.  Updated in real time while dragging and
   *  written back to `workflow.definition.nodes[].position` on mouseup so the
   *  positions survive a YAML round-trip. */
  private nodePositions = new Map<string, { x: number; y: number }>();

  // ── Edge creation ─────────────────────────────────────────────────────────

  /** ID of the source node while the user is drawing a new edge.
   *  Non-null means "connecting mode" is active (cursor becomes crosshair). */
  connectingFrom = signal<string | null>(null);

  /** Coordinates of the dashed preview line shown while drawing an edge.
   *  x1/y1 = source node output port; x2/y2 = current mouse position. */
  pendingLine = signal<{ x1: number; y1: number; x2: number; y2: number } | null>(null);

  // ── Workflow metadata editing (name / description) ────────────────────────

  /** True while the inline name/description edit form is visible in the header. */
  editingMeta = signal(false);
  editName = '';
  editDesc = '';

  // ── Node config side panel ────────────────────────────────────────────────

  /** Display label shown at the top of the config panel and on the node box.
   *  Stored as a signal so template bindings update immediately on node switch. */
  nodeLabel = signal('');

  /** Form values for all documented parameters of the selected node.
   *  Keys = param names, values = strings (coerced to proper types in
   *  `applyNodeConfig` before writing back to the definition).
   *  Using a signal ensures the template re-renders when `loadNodeForm` replaces
   *  the whole map during a node switch. */
  nodeConfigStr = signal<Record<string, string>>({});

  nodeDocs = computed(() => {
    const nid = this.selectedNodeId();
    const wf = this.workflow();
    if (!nid || !wf) return null;
    const node = wf.definition.nodes.find(n => n.id === nid);
    if (!node) return null;
    return NODE_DOCS.find(d => d.type === node.type) ?? null;
  });

  selectedNodeDef = computed(() => {
    const nid = this.selectedNodeId();
    const wf = this.workflow();
    if (!nid || !wf) return null;
    return wf.definition.nodes.find(n => n.id === nid) ?? null;
  });

  graphNodes = computed(() => {
    const wf = this.workflow();
    if (!wf) return [];
    return wf.definition.nodes.map((n, _i) => {
      const pos = this.nodePositions.get(n.id) ?? this._autoPos(n, _i, wf.definition.nodes);
      const meta = NODE_TYPES.find(t => t.type === n.type) ?? { color: '#607D8B', icon: 'help' };
      return {
        id: n.id,
        label: n.label || n.id,
        type: n.type,
        x: pos.x,
        y: pos.y,
        color: meta.color,
        icon: meta.icon,
        hasConditions: n.depends_on?.some(d => d.conditions?.length > 0) ?? false,
      };
    });
  });

  graphEdges = computed(() => {
    const wf = this.workflow();
    if (!wf) return [];
    const nodePos = new Map(this.graphNodes().map(n => [n.id, { x: n.x, y: n.y }]));
    return wf.definition.edges.map(e => {
      const src = nodePos.get(e.from);
      const dst = nodePos.get(e.to);
      if (!src || !dst) return null;
      const midX = (src.x + dst.x) / 2;
      const midY = (src.y + dst.y) / 2;
      const path = `M${src.x},${src.y + 16} C${src.x},${midY} ${dst.x},${midY} ${dst.x},${dst.y - 22}`;
      return { key: `${e.from}-${e.to}`, from: e.from, to: e.to, path, midX, midY, label: e.label };
    }).filter(Boolean) as { key: string; from: string; to: string; path: string; midX: number; midY: number; label?: string }[];
  });

  ngOnInit() {
    this.ucId = this.route.snapshot.paramMap.get('ucId')!;
    this.wfId = this.route.snapshot.paramMap.get('wfId')!;
    this.api.getWorkflow(this.ucId, this.wfId).subscribe(wf => {
      this.workflow.set(wf);
      this.yamlSource = wf.yaml_source ?? '';
      // Load positions from definition
      wf.definition.nodes.forEach(n => {
        if (n.position) this.nodePositions.set(n.id, n.position);
      });
    });
  }

  private _autoPos(node: WorkflowNode, _index: number, allNodes: WorkflowNode[]) {
    // Simple left-to-right layout based on dependency depth
    const depth = this._nodeDepth(node.id, allNodes);
    const sameDepth = allNodes.filter((_, i) => this._nodeDepth(allNodes[i].id, allNodes) === depth);
    const posInDepth = sameDepth.indexOf(node);
    return { x: 80 + depth * 200, y: 60 + posInDepth * 100 };
  }

  private _nodeDepth(nodeId: string, nodes: WorkflowNode[], visited = new Set<string>()): number {
    if (visited.has(nodeId)) return 0;
    visited.add(nodeId);
    const node = nodes.find(n => n.id === nodeId);
    if (!node || !node.depends_on?.length) return 0;
    return 1 + Math.max(...node.depends_on.map(d => this._nodeDepth(d.node_id, nodes, visited)));
  }

  selectNode(id: string) {
    const from = this.connectingFrom();
    if (from) {
      if (from !== id) this.addEdge(from, id);
      this.connectingFrom.set(null);
      this.pendingLine.set(null);
      return;
    }
    // Toggle off
    if (this.selectedNodeId() === id) {
      this.selectedNodeId.set(null);
      return;
    }
    // Slide out, then slide in the new node after leave animation completes
    this.selectedNodeId.set(null);
    setTimeout(() => {
      this.selectedNodeId.set(id);
      this.loadNodeForm(id);
    }, 200);
  }

  private loadNodeForm(nodeId: string) {
    const wf = this.workflow();
    if (!wf) return;
    const node = wf.definition.nodes.find(n => n.id === nodeId);
    if (!node) return;
    this.nodeLabel.set(node.label ?? node.id);
    const fresh: Record<string, string> = {};
    const docs = NODE_DOCS.find(d => d.type === node.type);
    if (docs) {
      for (const p of docs.params) fresh[p.name] = p.default ?? '';
    }
    for (const [k, v] of Object.entries(node.config)) {
      fresh[k] = typeof v === 'object' && v !== null ? JSON.stringify(v, null, 2) : String(v ?? '');
    }
    this.nodeConfigStr.set(fresh);
  }

  setNodeConfigField(key: string, val: string) {
    this.nodeConfigStr.update(cfg => ({ ...cfg, [key]: val }));
  }

  deleteNode(nodeId: string) {
    const wf = this.workflow();
    if (!wf) return;
    const nodes = wf.definition.nodes.filter(n => n.id !== nodeId);
    const edges = wf.definition.edges.filter(e => e.from !== nodeId && e.to !== nodeId);
    this.nodePositions.delete(nodeId);
    this.workflow.set({ ...wf, definition: { ...wf.definition, nodes, edges } });
    this.selectedNodeId.set(null);
    this.syncYaml();
  }

  applyNodeConfig() {
    const nid = this.selectedNodeId();
    const wf = this.workflow();
    if (!nid || !wf) return;
    const node = wf.definition.nodes.find(n => n.id === nid);
    if (!node) return;
    const docs = NODE_DOCS.find(d => d.type === node.type);
    const docParamNames = new Set(docs?.params.map(p => p.name) ?? []);

    const config: Record<string, unknown> = {};
    // Preserve undocumented params from original config
    for (const [k, v] of Object.entries(node.config)) {
      if (!docParamNames.has(k)) config[k] = v;
    }
    // Apply form values with type coercion
    for (const [k, raw] of Object.entries(this.nodeConfigStr())) {
      if (raw === '' || raw === undefined) continue;
      const p = docs?.params.find(p => p.name === k);
      if (!p) { config[k] = raw; continue; }
      if (p.type === 'integer') config[k] = parseInt(raw, 10);
      else if (p.type === 'float') config[k] = parseFloat(raw);
      else if (p.type === 'boolean') config[k] = raw === 'true';
      else if (p.type === 'object') { try { config[k] = JSON.parse(raw); } catch { config[k] = raw; } }
      else config[k] = raw;
    }
    const nodes = wf.definition.nodes.map(n =>
      n.id === nid ? { ...n, label: this.nodeLabel() || n.id, config } : n
    );
    this.workflow.set({ ...wf, definition: { ...wf.definition, nodes } });
    this.syncYaml();
    this.snack.open('Noeud mis à jour ✓', '', { duration: 2000 });
  }

  startConnect(event: MouseEvent, nodeId: string) {
    event.stopPropagation();
    const pos = this.nodePositions.get(nodeId) ?? { x: 0, y: 0 };
    this.connectingFrom.set(nodeId);
    this.pendingLine.set({ x1: pos.x, y1: pos.y + 33, x2: pos.x, y2: pos.y + 33 });
  }

  addEdge(from: string, to: string) {
    const wf = this.workflow();
    if (!wf) return;
    const already = wf.definition.edges.some(e => e.from === from && e.to === to);
    if (already) return;
    this.workflow.set({
      ...wf,
      definition: {
        ...wf.definition,
        edges: [...wf.definition.edges, { from, to }],
      },
    });
    this.syncYaml();
  }

  deleteEdge(from: string, to: string) {
    const wf = this.workflow();
    if (!wf) return;
    this.workflow.set({
      ...wf,
      definition: {
        ...wf.definition,
        edges: wf.definition.edges.filter(e => !(e.from === from && e.to === to)),
      },
    });
    this.syncYaml();
  }

  addNode(type: string) {
    const wf = this.workflow();
    if (!wf) return;
    const id = `${type}_${Date.now()}`;
    const newNode: WorkflowNode = {
      id, type, label: type, config: {}, depends_on: [],
      position: { x: 100 + Math.random() * 300, y: 100 + Math.random() * 200 },
    };
    this.nodePositions.set(id, newNode.position!);
    this.workflow.set({
      ...wf,
      definition: { ...wf.definition, nodes: [...wf.definition.nodes, newNode] },
    });
    this.syncYaml();
  }

  // ── Drag ────────────────────────────────────────────────────────────────────
  startDrag(event: MouseEvent, nodeId: string) {
    event.stopPropagation();
    this.draggingNodeId = nodeId;
    const pos = this.nodePositions.get(nodeId) ?? { x: 0, y: 0 };
    this.dragStart = { x: event.clientX / this.zoom - pos.x, y: event.clientY / this.zoom - pos.y };
  }

  onSvgMouseDown(event: MouseEvent) {
    if (this.connectingFrom()) {
      // Cancel connecting if clicking on empty canvas
      this.connectingFrom.set(null);
      this.pendingLine.set(null);
      return;
    }
    if (!this.draggingNodeId) {
      this.isPanning = true;
      this.panStart = { x: event.clientX - this.panX, y: event.clientY - this.panY };
    }
  }

  onSvgMouseMove(event: MouseEvent) {
    if (this.connectingFrom()) {
      const svgRect = this.svgCanvas.nativeElement.getBoundingClientRect();
      const x2 = (event.clientX - svgRect.left - this.panX) / this.zoom;
      const y2 = (event.clientY - svgRect.top - this.panY) / this.zoom;
      const pl = this.pendingLine();
      if (pl) this.pendingLine.set({ ...pl, x2, y2 });
    } else if (this.draggingNodeId) {
      const x = event.clientX / this.zoom - this.dragStart.x;
      const y = event.clientY / this.zoom - this.dragStart.y;
      this.nodePositions.set(this.draggingNodeId, { x, y });
      // Trigger recompute
      const wf = this.workflow();
      if (wf) this.workflow.set({ ...wf });
    } else if (this.isPanning) {
      this.panX = event.clientX - this.panStart.x;
      this.panY = event.clientY - this.panStart.y;
    }
  }

  onSvgMouseUp(_event: MouseEvent) {
    if (this.draggingNodeId) {
      // Write final position back into the definition, then sync YAML
      const wf = this.workflow();
      if (wf) {
        const pos = this.nodePositions.get(this.draggingNodeId);
        const nodes = wf.definition.nodes.map(n =>
          n.id === this.draggingNodeId ? { ...n, position: pos } : n
        );
        this.workflow.set({ ...wf, definition: { ...wf.definition, nodes } });
        this.syncYaml();
      }
    }
    this.draggingNodeId = null;
    this.isPanning = false;
  }

  private syncYaml() {
    const wf = this.workflow();
    if (!wf) return;
    this.yamlSource = jsyaml.dump(wf.definition, { indent: 2, lineWidth: -1 });
    this.yamlError.set(null);
  }

  startEditMeta() {
    const wf = this.workflow();
    this.editName = wf?.name ?? '';
    this.editDesc = wf?.description ?? '';
    this.editingMeta.set(true);
  }

  confirmMeta() {
    const name = this.editName.trim();
    if (!name) return;
    this.api.updateWorkflow(this.ucId, this.wfId, { name, description: this.editDesc.trim() || undefined })
      .subscribe({
        next: wf => {
          this.workflow.set(wf);
          this.editingMeta.set(false);
          this.snack.open('Workflow mis à jour ✓', '', { duration: 3000 });
        },
        error: e => this.snack.open(`Erreur: ${e.error?.detail ?? e.message}`, '', { duration: 5000 }),
      });
  }

  openNodeDocs(nodeType: string) {
    this.dialog.open(NodeDocDialogComponent, {
      data: nodeType,
      width: '680px',
      maxHeight: '80vh',
      panelClass: 'dark-dialog',
    });
  }

  resetView() { this.panX = 40; this.panY = 40; this.zoom = 1; }

  refreshGraph() {
    try {
      const parsed = jsyaml.load(this.yamlSource) as Record<string, unknown>;
      const wf = this.workflow();
      if (!wf) return;
      this.workflow.set({
        ...wf,
        definition: {
          name: (parsed['name'] as string) ?? wf.definition.name,
          description: parsed['description'] as string | undefined,
          version: (parsed['version'] as string) ?? wf.definition.version,
          nodes: (parsed['nodes'] as typeof wf.definition.nodes) ?? [],
          edges: (parsed['edges'] as typeof wf.definition.edges) ?? [],
          global_config: (parsed['global_config'] as Record<string, unknown>) ?? {},
        },
      });
      this.yamlError.set(null);
    } catch (e: unknown) {
      this.yamlError.set(e instanceof Error ? e.message : 'Erreur YAML');
    }
  }

  saveYaml() {
    this.api.updateWorkflow(this.ucId, this.wfId, { yaml_source: this.yamlSource }).subscribe({
      next: wf => {
        this.workflow.set(wf);
        this.snack.open('Workflow sauvegardé ✓', '', { duration: 3000 });
      },
      error: e => this.snack.open(`Erreur: ${e.error?.detail ?? e.message}`, '', { duration: 5000 }),
    });
  }
}
