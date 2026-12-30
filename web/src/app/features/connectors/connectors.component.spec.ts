import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { ConnectorsComponent } from './connectors.component';
import { AuthService } from '../../core/services/auth.service';
import { TranslationService } from '../../core/i18n/translation.service';
import { provideRouter } from '@angular/router';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
  isAdmin: vi.fn().mockReturnValue(false),
  getUserRole: vi.fn().mockReturnValue('MANAGER'),
  getUser: vi.fn().mockReturnValue({ id: 'u1', organization_id: 'org-abc' }),
};

const apiConnector = {
  id: 'conn-1',
  name: 'My GitLab',
  connector_type: 'REPO_CODIGO',
  status: 'ACTIVO',
};

describe('ConnectorsComponent', () => {
  let component: ConnectorsComponent;
  let fixture: ComponentFixture<ConnectorsComponent>;
  let httpCtrl: HttpTestingController;

  const flushInitRequests = () => {
    httpCtrl.expectOne('/api/v1/organizations/org-abc/connectors').flush([]);
    httpCtrl.expectOne('/api/v1/connectors/types').flush({ implementations: [], by_type: {} });
  };

  beforeEach(() => {
    vi.clearAllMocks();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: authMock },
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    fixture = TestBed.createComponent(ConnectorsComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl?.verify();
    TestBed.resetTestingModule();
  });

  describe('submitConnector', () => {
    beforeEach(() => {
      component.ngOnInit();
      flushInitRequests();
    });

    it('should PATCH existing connector', () => {
      const existing = { id: 'conn-1', name: 'Old', type: 'gitlab', implementation: 'gitlab', status: 'active' as const, global: false };
      component.globalConnectors.set([existing]);
      component.openEdit(existing);
      component.connectorForm.patchValue({ name: 'Updated', connectorType: 'REPO_CODIGO', connectorImplementation: 'gitlab' });
      component.selectedImplementation.set('gitlab');
      component.submitConnector();
      const req = httpCtrl.expectOne('/api/v1/organizations/org-abc/connectors/conn-1');
      expect(req.request.method).toBe('PATCH');
      req.flush({ ...apiConnector, id: 'conn-1', name: 'Updated' });
      expect(component.showModal()).toBe(false);
    });

    it('should set modalError on failure', () => {
      component.openCreate();
      component.connectorForm.setValue({ name: 'X', connectorType: 'REPO_CODIGO', connectorImplementation: 'gitlab' });
      component.selectedImplementation.set('gitlab');
      component.submitConnector();
      httpCtrl.expectOne('/api/v1/organizations/org-abc/connectors').flush(
        { detail: 'Token invalid' },
        { status: 422, statusText: 'Unprocessable' }
      );
      expect(component.modalError()).toBe('Token invalid');
    });
  });

  describe('testConnector', () => {
    beforeEach(() => {
      component.ngOnInit();
      flushInitRequests();
    });

    it('should set and clear testingId', () => {
      const conn = { id: 'conn-1', name: 'X', type: 'gitlab', implementation: 'gitlab', status: 'active' as const, global: false };
      component.testConnector(conn);
      expect(component.testingId()).toBe('conn-1');
      httpCtrl.expectOne('/api/v1/organizations/org-abc/connectors/conn-1/test').flush({});
      expect(component.testingId()).toBeNull();
    });
  });

  describe('toggleConnector', () => {
    beforeEach(() => {
      component.ngOnInit();
      flushInitRequests();
    });

    it('should POST to /toggle with INACTIVO when connector is active', () => {
      const conn = { id: 'conn-1', name: 'X', type: 'gitlab', implementation: 'gitlab', status: 'active' as const, global: false };
      component.globalConnectors.set([conn]);
      component.toggleConnector(conn);
      const req = httpCtrl.expectOne('/api/v1/organizations/org-abc/connectors/conn-1/toggle');
      expect(req.request.method).toBe('POST');
      expect(req.request.body.status).toBe('INACTIVO');
      req.flush({ id: 'conn-1', name: 'X', connector_type: 'REPO_CODIGO', status: 'INACTIVO', created_at: '2025-01-01T00:00:00Z' });
      expect(component.globalConnectors()[0].status).toBe('inactive');
    });
  });

  describe('custom connector (select field)', () => {
    beforeEach(() => {
      fixture.detectChanges();
      flushInitRequests();
    });

    const customImpl = {
      implementation: 'CUSTOM',
      metadata: { name: 'Custom' },
      config_schema: {
        base_url: { type: 'string', label: 'connector_field.base_url', required: true },
        auth_type: {
          type: 'select',
          label: 'connector_field.auth_type',
          required: true,
          default: 'bearer',
          options: [
            { value: 'none', label: 'connector_field.auth_type_none' },
            { value: 'bearer', label: 'connector_field.auth_type_bearer' },
          ],
        },
      },
    };

    it('walks from category to system to settings using the radio buttons', () => {
      component.connectorTypes.set({ by_type: { SISTEMA_DOCUMENTAL: [customImpl] } } as any);
      component.openCreate();
      fixture.detectChanges();
      const host: HTMLElement = fixture.nativeElement;
      const next = () => {
        component.submitStep();
        fixture.detectChanges();
      };

      next();
      expect(component.step()).toBe(1);

      host.querySelector<HTMLInputElement>('input[formcontrolname="connectorType"]')!.click();
      next();
      host.querySelector<HTMLInputElement>('input[formcontrolname="connectorImplementation"]')!.click();
      next();

      expect(component.step()).toBe(3);
      expect(host.querySelector('input[placeholder="connector_field.base_url"]')).toBeTruthy();
    });

    it('associates each configuration label with its unique control', () => {
      component.openCreate();
      component.availableImplementations.set([{
        ...customImpl,
        config_schema: {
          ...customImpl.config_schema,
          token: { type: 'string', label: 'connector_field.token', required: false, sensitive: true },
        },
      } as any]);
      component.onImplementationChange({ target: { value: 'CUSTOM' } } as unknown as Event);
      component.step.set(3);
      fixture.detectChanges();

      const host: HTMLElement = fixture.nativeElement;
      const fields = [
        host.querySelector<HTMLSelectElement>('select[id$="-auth_type"]'),
        host.querySelector<HTMLInputElement>('input[placeholder="connector_field.base_url"]'),
        host.querySelector<HTMLInputElement>('input[placeholder="connector_field.token"]'),
      ];
      expect(fields.map(field => field?.type)).toEqual(['select-one', 'text', 'password']);
      const labels = Array.from(host.querySelectorAll('label'));
      for (const field of fields) {
        expect(field?.id).toBeTruthy();
        expect(host.querySelectorAll(`[id="${field?.id}"]`)).toHaveLength(1);
        expect(labels.find(label => label.htmlFor === field?.id)?.control).toBe(field);
      }
    });

    it('submits the selected auth_type value as part of credentials', () => {
      component.openCreate();
      component.availableImplementations.set([customImpl as any]);
      component.onImplementationChange({ target: { value: 'CUSTOM' } } as unknown as Event);
      component.selectedImplementation.set('CUSTOM');
      component.connectorForm.patchValue({
        name: 'Mi sistema',
        connectorType: 'SISTEMA_DOCUMENTAL',
        connectorImplementation: 'CUSTOM',
      });
      (component.connectorForm as any).patchValue({
        base_url: 'https://internal.example.com',
        auth_type: 'none',
      });
      component.submitConnector();
      const req = httpCtrl.expectOne('/api/v1/organizations/org-abc/connectors');
      expect(req.request.body.credentials.auth_type).toBe('none');
      req.flush({ id: 'custom-1', name: 'Mi sistema', connector_type: 'SISTEMA_DOCUMENTAL', status: 'ACTIVO', created_at: '2025-01-01T00:00:00Z' });
    });
  });

  describe('template rendering', () => {
    const mockConn = { id: 'c1', name: 'GitLab', type: 'gitlab', implementation: 'gitlab', status: 'active' as const, global: false };

    const renderTemplate = () => {
      fixture.detectChanges();
      flushInitRequests();
    };

    it('should render list of connectors', () => {
      component.loading.set(false);
      component.globalConnectors.set([mockConn]);
      renderTemplate();
    });
  });
});
