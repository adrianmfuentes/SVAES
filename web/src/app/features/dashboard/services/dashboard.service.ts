import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { forkJoin, Observable, of } from 'rxjs';
import { catchError, map, shareReplay, switchMap } from 'rxjs/operators';

export interface TemporalPoint { date: string; valid: number; with_warnings: number; invalid: number; incomplete?: number; }
export interface FailedRule { rule_id: string; rule_name: string; count: number; percentage: number; }

export interface DashboardMetrics {
  total_releases: number;
  valid_releases: number;
  invalid_releases: number;
  pending_releases: number;
  total_verifications: number;
  pass_rate: number;
  temporal_data: TemporalPoint[];
  top_failed_rules: FailedRule[];
}

export interface Project {
  id: string;
  name: string;
}

export interface RecentRelease {
  id: string;
  name?: string;
  version?: string;
  status?: string;
  verdict?: string;
  created_at: string;
  project_name?: string;
}

@Injectable({ providedIn: 'root' })
export class DashboardService {
  private readonly http = inject(HttpClient);
  private projects$!: Observable<Project[]>;

  getMetrics(): Observable<DashboardMetrics> {
    return this.http.get<DashboardMetrics>('/api/v1/dashboard/metrics');
  }

  getProjects(): Observable<Project[]> {
    this.projects$ ??= this.http.get<Project[]>('/api/v1/projects').pipe(
      catchError(() => of([] as Project[])),
      shareReplay({ bufferSize: 1, refCount: false }),
    );
    return this.projects$;
  }

  private static attachProjectName(projectName: string) {
    return (releases: RecentRelease[]) => releases.map(r => ({ ...r, project_name: projectName }));
  }

  getRecentReleases(): Observable<RecentRelease[]> {
    return this.getProjects().pipe(
      switchMap(projects => {
        if (!projects.length) return of([] as RecentRelease[]);
        const calls = projects.slice(0, 5).map(p =>
          this.http.get<RecentRelease[]>(`/api/v1/projects/${p.id}/releases`).pipe(
            map(DashboardService.attachProjectName(p.name)),
            catchError(() => of([] as RecentRelease[]))
          )
        );
        return forkJoin(calls).pipe(
          map(all =>
            all.flat()
              .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
              .slice(0, 10)
          )
        );
      }),
      catchError(() => of([] as RecentRelease[]))
    );
  }
}
