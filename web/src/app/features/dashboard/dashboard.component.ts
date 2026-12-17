import { Component, DestroyRef, OnInit, computed, inject, signal } from '@angular/core';
import { TranslationService } from '../../core/i18n/translation.service';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize, interval, switchMap, startWith } from 'rxjs';
import {
  DashboardService,
  DashboardMetrics,
  RecentRelease,
} from './services/dashboard.service';
import { StatusSheetComponent } from './components/status-sheet/status-sheet.component';
import { SuccessRateChartComponent } from './components/success-rate-chart/success-rate-chart.component';
import { TopFailedRulesComponent } from './components/top-failed-rules/top-failed-rules.component';
import { RecentReleasesTableComponent } from './components/recent-releases-table/recent-releases-table.component';
import { TranslatePipe } from '../../core/i18n/translate.pipe';

const NO_PARAMS: Record<string, number> = {};

interface Headline {
  readonly key: string;
  readonly params: Record<string, number>;
  readonly tone: 'invalid' | 'pending' | 'ok';
}

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [
    TranslatePipe,
    StatusSheetComponent,
    SuccessRateChartComponent,
    TopFailedRulesComponent,
    RecentReleasesTableComponent,
  ],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  private readonly svc = inject(DashboardService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly ts = inject(TranslationService);

  metricsLoading = signal(true);
  metricsError = signal<string | null>(null);
  metrics = signal<DashboardMetrics | null>(null);

  releasesLoading = signal(true);
  releasesError = signal<string | null>(null);
  recentReleases = signal<RecentRelease[]>([]);

  ngOnInit(): void {
    this.loadMetrics();
    this.loadRecentReleases();
    interval(30_000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.now.set(Date.now()));
  }

  /** Epoch ms of the last successful metrics load. */
  private readonly loadedAt = signal<number | null>(null);
  /** Ticks every 30 s so the relative age stays honest without re-fetching. */
  private readonly now = signal(Date.now());
  /** True while a manual refresh is in flight; the figures stay on screen meanwhile. */
  refreshing = signal(false);

  /** Clock time of the last load, e.g. 23:27. */
  updatedAt = computed(() => {
    const t = this.loadedAt();
    return t === null ? null : new Date(t).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
  });

  /** How long ago, as a translation key and count. */
  age = computed<{ key: string; params: Record<string, number> } | null>(() => {
    const t = this.loadedAt();
    if (t === null) return null;
    const minutes = Math.floor(Math.max(0, this.now() - t) / 60_000);
    if (minutes < 1) return { key: 'dashboard.updated_now', params: NO_PARAMS };
    if (minutes < 60) return { key: 'dashboard.updated_min', params: { n: minutes } };
    return { key: 'dashboard.updated_hours', params: { n: Math.floor(minutes / 60) } };
  });

  refresh(): void {
    if (this.refreshing()) return;
    this.refreshing.set(true);
    this.loadMetrics();
  }

  /** The sentence the page answers first: what stands between the team and a release. */
  headline = computed<Headline | null>(() => {
    const m = this.metrics();
    if (!m) return null;
    if (m.invalid_releases > 0) {
      const key = m.invalid_releases === 1 ? 'dashboard.headline_invalid_one' : 'dashboard.headline_invalid_other';
      return { key, params: { n: m.invalid_releases }, tone: 'invalid' };
    }
    if (m.pending_releases > 0) {
      const key = m.pending_releases === 1 ? 'dashboard.headline_pending_one' : 'dashboard.headline_pending_other';
      return { key, params: { n: m.pending_releases }, tone: 'pending' };
    }
    if (m.total_releases > 0) return { key: 'dashboard.headline_ok', params: NO_PARAMS, tone: 'ok' };
    return { key: 'dashboard.headline_empty', params: NO_PARAMS, tone: 'pending' };
  });

  private loadMetrics(): void {
    // Skeleton only on the first load; a refresh keeps the current figures visible.
    this.metricsLoading.set(this.metrics() === null);
    this.metricsError.set(null);
    this.svc
      .getMetrics()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          this.metricsLoading.set(false);
          this.refreshing.set(false);
        }),
      )
      .subscribe({
        next: (data) => {
          this.metrics.set(data);
          this.loadedAt.set(Date.now());
          this.now.set(Date.now());
        },
        error: () => this.metricsError.set(this.ts.translateInstant('system.error.loading_metrics')),
      });
  }

  private loadRecentReleases(): void {
    this.releasesLoading.set(true);
    this.releasesError.set(null);
    interval(10000).pipe(
      startWith(0),
      takeUntilDestroyed(this.destroyRef),
      switchMap(() => this.svc.getRecentReleases()),
    ).subscribe({
      next: (data) => {
        this.releasesLoading.set(false);
        this.recentReleases.set(data);
      },
      error: () => {
        this.releasesLoading.set(false);
        this.releasesError.set(this.ts.translateInstant('releases.loading_error'));
      },
    });
  }
}
