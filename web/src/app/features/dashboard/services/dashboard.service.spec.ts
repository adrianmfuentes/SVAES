import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { DashboardService, DashboardMetrics, Project, RecentRelease } from './dashboard.service';
import { firstValueFrom } from 'rxjs';

describe('DashboardService', () => {
  let service: DashboardService;
  let controller: HttpTestingController;

  beforeEach(() => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), DashboardService],
    });
    service = TestBed.inject(DashboardService);
    controller = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    controller?.verify();
    TestBed.resetTestingModule();
  });

  describe('getRecentReleases', () => {
    it('should fetch releases per project, flatten and sort by date descending', async () => {
      const mockProjects: Project[] = [
        { id: 'p1', name: 'Alpha' },
        { id: 'p2', name: 'Beta' },
      ];

      const alphaReleases: RecentRelease[] = [
        {
          id: 'r1',
          name: 'R1',
          version: '1.0.0',
          verdict: 'VALID',
          created_at: '2025-01-10T00:00:00Z',
        },
      ];

      const betaReleases: RecentRelease[] = [
        {
          id: 'r2',
          name: 'R2',
          version: '2.0.0',
          verdict: 'VALID',
          created_at: '2025-01-15T00:00:00Z',
        },
        {
          id: 'r3',
          name: 'R3',
          version: '2.1.0',
          verdict: 'INVALID',
          created_at: '2025-01-05T00:00:00Z',
        },
      ];

      const promise = firstValueFrom(service.getRecentReleases());

      // First: projects request
      const projectsReq = controller.expectOne('/api/v1/projects');
      projectsReq.flush(mockProjects);

      // Then: release requests per project (max 5)
      const alphaReq = controller.expectOne('/api/v1/projects/p1/releases');
      alphaReq.flush(alphaReleases);

      const betaReq = controller.expectOne('/api/v1/projects/p2/releases');
      betaReq.flush(betaReleases);

      const result = await promise;

      expect(result.length).toBe(3);
      // Should be sorted by date descending: 2025-01-15 first, then 2025-01-10, then 2025-01-05
      expect(result[0].id).toBe('r2');
      expect(result[1].id).toBe('r1');
      expect(result[2].id).toBe('r3');
      // Project names should be attached
      expect(result[0].project_name).toBe('Beta');
      expect(result[1].project_name).toBe('Alpha');
      expect(result[2].project_name).toBe('Beta');
    });
  });
});
