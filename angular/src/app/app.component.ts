import { Component } from '@angular/core';
import { RouterOutlet, RouterLink, RouterLinkActive } from '@angular/router';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatIconModule } from '@angular/material/icon';
import { MatListModule } from '@angular/material/list';
import { MatButtonModule } from '@angular/material/button';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    RouterOutlet, RouterLink, RouterLinkActive,
    MatToolbarModule, MatSidenavModule, MatIconModule, MatListModule, MatButtonModule,
  ],
  template: `
    <mat-sidenav-container style="height:100vh">
      <!-- Sidebar -->
      <mat-sidenav mode="side" opened style="width:240px; background:#1a1a2e; padding-top:8px">
        <div style="padding:16px; display:flex; align-items:center; gap:8px">
          <mat-icon style="color:#7c4dff; font-size:28px">psychology</mat-icon>
          <span style="font-size:1.1rem; font-weight:600; color:#e0e0e0">GenAI Platform</span>
        </div>
        <mat-nav-list>
          <a mat-list-item class="menu_option" routerLink="/use-cases" routerLinkActive="active-nav">
            <mat-icon matListItemIcon>folder_special</mat-icon>
            <span class="white" matListItemTitle>Use Cases</span>
          </a>
          <a mat-list-item class="menu_option" routerLink="/dashboard" routerLinkActive="active-nav">
            <mat-icon matListItemIcon>dashboard</mat-icon>
            <span class="white" matListItemTitle>Dashboard</span>
          </a>
          <a mat-list-item class="menu_option" routerLink="/monitoring" routerLinkActive="active-nav">
            <mat-icon matListItemIcon>monitoring</mat-icon>
            <span class="white" matListItemTitle>Monitoring</span>
          </a>
          <a mat-list-item class="menu_option" routerLink="/prompts" routerLinkActive="active-nav">
            <mat-icon matListItemIcon>edit_note</mat-icon>
            <span class="white" matListItemTitle>Prompts</span>
          </a>
          <a mat-list-item class="menu_option" routerLink="/docs" routerLinkActive="active-nav">
            <mat-icon matListItemIcon>menu_book</mat-icon>
            <span class="white" matListItemTitle>Documentation</span>
          </a>
        </mat-nav-list>
      </mat-sidenav>

      <!-- Main content -->
      <mat-sidenav-content style="background:#121212">
        <mat-toolbar color="primary" style="background:#1a1a2e; border-bottom:1px solid #333">
          <span style="flex:1"></span>
          <mat-icon style="color:#7c4dff; margin-right:8px">person</mat-icon>
          <span style="font-size:0.85rem; color:#aaa">Admin</span>
        </mat-toolbar>
        <router-outlet />
      </mat-sidenav-content>
    </mat-sidenav-container>
  `,
  styles: [`
    .active-nav { background: rgba(118, 78, 228, 0.15) !important; }
    .active-nav mat-icon { color: #7c4dff; }
    .white { color: #ffffff;}
  `],
})
export class AppComponent {}
