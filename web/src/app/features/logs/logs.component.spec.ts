import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { LogsComponent } from './logs.component';
import { TranslationService } from '../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const makeLogs = (n: number) =>
  Array.from({ length: n }, (_, i) => ({
    id: `log${i}`,
    timestamp: '2025-01-01T00:00:00Z',
    action: 'LOGIN',
    category: 'auth',
    actor_id: `user-id-${i}`,
    actor_role: 'OPERATOR',
    result: 'success' as const,
    ip_address: `192.168.1.${i}`,
  }));

describe('LogsComponent', () => {
  let component: LogsComponent;
  let httpCtrl: HttpTestingController;

  beforeEach(() => {
    vi.clearAllMocks();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    const fixture = TestBed.createComponent(LogsComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpCtrl.verify());

  describe('ngOnInit / HTTP', () => {
    it('should load logs on init', () => {
      const logs = makeLogs(5);
      component.ngOnInit();
      httpCtrl.expectOne('/api/v1/audit/logs?limit=500').flush({ total: 5, logs });
      expect(component.allLogs()).toHaveLength(5);
      expect(component.filtered()).toHaveLength(5);
      expect(component.loading()).toBe(false);
      expect(component.notAvailable()).toBe(false);
    });
  });

  describe('resetFilters', () => {
    it('should clear filterCategory and filterResult', () => {
      const logs = makeLogs(3);
      component.allLogs.set(logs);
      component.filtered.set(logs);
      component.filterCategory = 'admin';
      component.filterResult = 'failure';
      component.resetFilters();
      expect(component.filterCategory).toBe('');
      expect(component.filterResult).toBe('');
      expect(component.filtered()).toHaveLength(3);
    });
  });
});
