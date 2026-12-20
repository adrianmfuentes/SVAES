import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { of } from 'rxjs';
import { ImportArtifactsDialogComponent } from './import-artifacts-dialog.component';
import { TranslationService } from '../../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const connector = {
  id: 'c1',
  name: 'JIRA',
  connector_type: 'GESTOR_TAREAS',
  connector_implementation: 'JIRA',
  status: 'active',
  created_at: '',
};

describe('ImportArtifactsDialogComponent', () => {
  let component: ImportArtifactsDialogComponent;
  let fixture: ComponentFixture<ImportArtifactsDialogComponent>;
  let httpCtrl: HttpTestingController;
  let reload: ReturnType<typeof vi.fn<() => void>>;
  let closed: ReturnType<typeof vi.fn<() => void>>;

  beforeEach(() => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
      ],
    });
    fixture = TestBed.createComponent(ImportArtifactsDialogComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
    reload = vi.fn<() => void>();
    closed = vi.fn<() => void>();
    fixture.componentRef.setInput('releaseId', 'rel-1');
    fixture.componentRef.setInput('orgId', 'org-1');
    fixture.componentRef.setInput('reloadArtifacts', reload);
    component.closed.subscribe(closed);
  });

  afterEach(() => {
    httpCtrl.verify();
    TestBed.resetTestingModule();
  });

  describe('importArtifacts', () => {

    it('should stay open and show the error when the import fails', () => {
      component.importConnector.set(connector);
      component.importExternalRef.set('REF-1');
      component.importArtifacts();
      httpCtrl
        .expectOne('/api/v1/releases/rel-1/artifacts/import')
        .flush({ detail: 'nope' }, { status: 400, statusText: 'Bad' });
      expect(component.importError()).toBe('nope');
      expect(closed).not.toHaveBeenCalled();
    });
  });

  describe('onConnectorSelect', () => {
    const connJira = {
      id: 'c1',
      name: 'JIRA',
      connector_type: 'GESTOR_TAREAS',
      connector_implementation: 'JIRA',
      status: 'active',
      created_at: '2025-01-01',
    };
    const connGitHub = {
      id: 'c2',
      name: 'GitHub',
      connector_type: 'REPO_CODIGO',
      connector_implementation: 'GITHUB',
      status: 'active',
      created_at: '2025-01-01',
    };
    const connDoc = {
      id: 'c3',
      name: 'SharePoint',
      connector_type: 'SISTEMA_DOCUMENTAL',
      connector_implementation: 'SP',
      status: 'active',
      created_at: '2025-01-01',
    };
    const connUnknown = {
      id: 'c4',
      name: 'Custom',
      connector_type: 'UNKNOWN_TYPE',
      connector_implementation: 'CUSTOM',
      status: 'active',
      created_at: '2025-01-01',
    };

    beforeEach(() => {
      fixture.componentRef.setInput('orgConnectors', [connJira, connGitHub, connDoc, connUnknown]);
    });

    it('should set importConnector and auto-set artifactType from CONNECTOR_TYPE_TO_ARTIFACT', () => {
      component.onConnectorSelect('c3');
      httpCtrl.expectOne('/api/v1/organizations/org-1/connectors/c3/browse').flush([]);
      expect(component.importConnector()?.id).toBe('c3');
      expect(component.importArtifactType()).toBe('DOCUMENTO');
      expect(component.importExternalRef()).toBe('');
      expect(component.importDescription()).toBe('');
    });
  });
});
