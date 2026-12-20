import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { SystemComponent } from './system.component';
import { TranslationService } from '../../core/i18n/translation.service';
import { provideRouter } from '@angular/router';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const healthOk = { version: '1.2.3', service: 'SVAES API' };
const mockOrg = { id: 'org-1', name: 'Test Org' };
const mockUser = { id: 'u1', role: 'OPERATOR', is_active: true };
const mockConnType = { type: 'REPO_CODIGO' };

describe('SystemComponent', () => {
  let component: SystemComponent;
  let fixture: ComponentFixture<SystemComponent>;
  let httpCtrl: HttpTestingController;

  const flushAll = () => {
    httpCtrl.expectOne('/health').flush(healthOk);
    httpCtrl.expectOne('/api/v1/organizations').flush([mockOrg]);
    httpCtrl.expectOne('/api/v1/admin/users?limit=200').flush([mockUser]);
    httpCtrl.expectOne('/api/v1/connectors/types').flush([mockConnType]);
  };

  beforeEach(() => {
    vi.clearAllMocks();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    fixture = TestBed.createComponent(SystemComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    component?.ngOnDestroy();
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('executeReload', () => {
    beforeEach(() => {
      component.loadAll();
      flushAll();
    });

    it('should set reloadError on failure', () => {
      component.executeReload();
      httpCtrl.expectOne('/api/v1/admin/rules/reload').flush(
        { detail: 'Engine unavailable' },
        { status: 503, statusText: 'Error' }
      );
      expect(component.reloadError()).toBe('Engine unavailable');
      expect(component.reloading()).toBe(false);
    });
  });

  describe('buildServiceCards edge cases', () => {
    it('should set api as down when all endpoints fail', () => {
      component.loadAll();
      httpCtrl.expectOne('/health').flush('', { status: 503, statusText: 'Error' });
      httpCtrl.expectOne('/api/v1/organizations').flush('', { status: 503, statusText: 'Error' });
      httpCtrl.expectOne('/api/v1/admin/users?limit=200').flush('', { status: 503, statusText: 'Error' });
      httpCtrl.expectOne('/api/v1/connectors/types').flush('', { status: 503, statusText: 'Error' });
      const services = component.services();
      const apiSvc = services.find(s => s.name === 'system.service_api');
      expect(apiSvc?.status).toBe('down');
    });
  });
});
