import { Component, Inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { NODE_DOCS, NodeDoc } from './node-docs.data';

@Component({
  selector: 'app-node-doc-dialog',
  standalone: true,
  imports: [
    CommonModule,
    MatDialogModule, MatButtonModule, MatIconModule,
    MatTabsModule, MatTooltipModule, MatSnackBarModule,
  ],
  template: `
    @if (doc) {
      <!-- Dialog title bar -->
      <div style="display:flex; align-items:center; gap:12px; padding:20px 24px 12px;
                  border-bottom:1px solid #2a2a3e; background:#1a1a2e">
        <div style="display:flex; align-items:center; justify-content:center;
                    width:36px; height:36px; border-radius:8px; flex-shrink:0"
          [style.background]="doc.color + '22'">
          <mat-icon [style.color]="doc.color">{{ doc.icon }}</mat-icon>
        </div>
        <div style="flex:1; min-width:0">
          <div style="display:flex; align-items:center; gap:10px">
            <code style="font-size:1rem; font-weight:700; padding:2px 10px; border-radius:4px;
                         background:#0d0d1a" [style.color]="doc.color">{{ doc.type }}</code>
            <span style="color:#aaa; font-size:0.82rem; white-space:nowrap; overflow:hidden;
                         text-overflow:ellipsis">{{ doc.tagline }}</span>
          </div>
        </div>
        <button mat-icon-button (click)="close()" style="color:#888; flex-shrink:0">
          <mat-icon>close</mat-icon>
        </button>
      </div>

      <!-- Content -->
      <div style="padding:20px 24px; overflow-y:auto; max-height:calc(80vh - 80px); background:#121212">

        <!-- Description -->
        <p style="color:#ccc; line-height:1.65; margin:0 0 20px; font-size:0.9rem">
          {{ doc.description }}
        </p>

        <mat-tab-group animationDuration="120ms" style="margin-top:4px">

          <!-- Parameters tab -->
          <mat-tab label="Paramètres">
            <div style="padding-top:16px">
              @if (doc.params.length === 0) {
                <p style="color:#555; font-style:italic; font-size:0.85rem">Aucun paramètre.</p>
              }
              @for (p of doc.params; track p.name) {
                <div style="border:1px solid #2a2a3e; border-radius:6px; padding:12px 14px;
                            margin-bottom:10px; background:#0d0d1a">

                  <!-- Param header -->
                  <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:6px">
                    <code style="color:#cdd6f4; font-size:0.88rem; font-weight:600">{{ p.name }}</code>
                    <span style="background:#1e1e3a; color:#aaa; font-size:0.7rem;
                                 padding:2px 7px; border-radius:10px">{{ p.type }}</span>
                    @if (p.required) {
                      <span style="background:#b71c1c22; color:#ef9a9a; font-size:0.7rem;
                                   padding:2px 7px; border-radius:10px; border:1px solid #b71c1c44">
                        requis
                      </span>
                    } @else {
                      <span style="background:#1b5e2022; color:#a5d6a7; font-size:0.7rem;
                                   padding:2px 7px; border-radius:10px; border:1px solid #1b5e2044">
                        optionnel
                      </span>
                    }
                    @if (p.default !== undefined) {
                      <span style="color:#555; font-size:0.72rem; margin-left:4px">
                        défaut :&nbsp;<code style="color:#777">{{ p.default }}</code>
                      </span>
                    }
                  </div>

                  <!-- Description -->
                  <p style="color:#bbb; font-size:0.82rem; margin:0 0 4px; line-height:1.5">
                    {{ p.description }}
                  </p>

                  <!-- Allowed values -->
                  @if (p.values) {
                    <div style="display:flex; gap:5px; flex-wrap:wrap; margin-top:6px">
                      @for (v of p.values; track v) {
                        <code style="background:#1a1a2e; color:#ce93d8; font-size:0.72rem;
                                     padding:1px 7px; border-radius:4px; border:1px solid #333">
                          {{ v }}
                        </code>
                      }
                    </div>
                  }

                  <!-- Example -->
                  @if (p.example) {
                    <div style="margin-top:8px">
                      <span style="color:#444; font-size:0.68rem; text-transform:uppercase;
                                   letter-spacing:.06em">Exemple</span>
                      <pre style="background:#060610; color:#a8cc8c; padding:7px 10px;
                                  border-radius:4px; font-size:0.72rem; margin:4px 0 0;
                                  white-space:pre-wrap; overflow:auto">{{ p.example }}</pre>
                    </div>
                  }
                </div>
              }
            </div>
          </mat-tab>

          <!-- YAML example tab -->
          <mat-tab label="Exemple YAML">
            <div style="padding-top:16px; position:relative">
              <button mat-icon-button
                style="position:absolute; top:4px; right:4px; color:#666; z-index:1"
                matTooltip="Copier" (click)="copyYaml()">
                <mat-icon style="font-size:16px; width:16px; height:16px">content_copy</mat-icon>
              </button>
              <pre style="background:#060610; color:#cdd6f4; padding:16px 14px; border-radius:6px;
                          font-size:0.78rem; overflow:auto; white-space:pre; margin:0;
                          border:1px solid #2a2a3e; padding-right:40px">{{ doc.yamlExample }}</pre>
            </div>
          </mat-tab>

        </mat-tab-group>
      </div>
    } @else {
      <div style="padding:40px; text-align:center; color:#555; background:#121212">
        <mat-icon style="font-size:40px; width:40px; height:40px">help_outline</mat-icon>
        <p>Documentation non disponible pour ce type de noeud.</p>
        <button mat-button (click)="close()">Fermer</button>
      </div>
    }
  `,
})
export class NodeDocDialogComponent {
  doc: NodeDoc | undefined;

  constructor(
    private dialogRef: MatDialogRef<NodeDocDialogComponent>,
    @Inject(MAT_DIALOG_DATA) public nodeType: string,
    private snack: MatSnackBar,
  ) {
    this.doc = NODE_DOCS.find(n => n.type === nodeType);
  }

  close() { this.dialogRef.close(); }

  copyYaml() {
    if (this.doc) navigator.clipboard.writeText(this.doc.yamlExample);
    this.snack.open('Copié ✓', '', { duration: 2000 });
  }
}
