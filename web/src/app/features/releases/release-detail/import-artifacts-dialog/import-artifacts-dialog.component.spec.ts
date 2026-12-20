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
    it('should ask for a connector and a reference', () => {
      component.importArtifacts();
      expect(component.importError()).toBe('release.select_connector_error');
    });

    it('should import, close and reload the artifact list', () => {
      component.importConnector.set(connector);
      component.importExternalRef.set('REF-1');
      component.importArtifacts();
      httpCtrl.expectOne('/api/v1/releases/rel-1/artifacts/import').flush({});
      expect(closed).toHaveBeenCalled();
      expect(reload).toHaveBeenCalled();
    });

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

    it('should set type to TAREA for GESTOR_TAREAS connector', () => {
      component.onConnectorSelect('c1');
      httpCtrl.expectOne('/api/v1/organizations/org-1/connectors/c1/browse').flush([]);
      expect(component.importConnector()?.id).toBe('c1');
      expect(component.importArtifactType()).toBe('TAREA');
    });

    it('should set type to CODIGO for REPO_CODIGO connector', () => {
      component.onConnectorSelect('c2');
      httpCtrl.expectOne('/api/v1/organizations/org-1/connectors/c2/browse').flush([]);
      expect(component.importConnector()?.id).toBe('c2');
      expect(component.importArtifactType()).toBe('CODIGO');
    });

    it('should default to TAREA for unknown connector type', () => {
      component.onConnectorSelect('c4');
      httpCtrl.expectOne('/api/v1/organizations/org-1/connectors/c4/browse').flush([]);
      expect(component.importConnector()?.id).toBe('c4');
      expect(component.importArtifactType()).toBe('TAREA');
    });

    it('should set importConnector to null for non-existent connector ID', () => {
      component.importConnector.set(connJira);
      component.onConnectorSelect('non-existent');
      expect(component.importConnector()).toBeNull();
      expect(component.importExternalRef()).toBe('');
      expect(component.importDescription()).toBe('');
    });
  });

  describe('selectBrowseItem', () => {
    it('should set importExternalRef and importDescription', () => {
      const item = { ref: 'REF-123', title: 'Test Item', subtitle: 'SUB' };
      component.selectBrowseItem(item);
      expect(component.importExternalRef()).toBe('REF-123');
      expect(component.importDescription()).toBe('Test Item');
    });
  });

  describe('clearBrowseSelection', () => {
    it('should clear ref and description', () => {
      component.importExternalRef.set('REF-1');
      component.importDescription.set('desc');
      component.clearBrowseSelection();
      expect(component.importExternalRef()).toBe('');
      expect(component.importDescription()).toBe('');
    });
  });

  describe('onBrowseSearchInput', () => {
    it('should set browseSearch and call subject.next', () => {
      component.browseSearch.set('');
      component.onBrowseSearchInput('test query');
      expect(component.browseSearch()).toBe('test query');
    });
  });

  describe('filteredBrowseItems', () => {
    const items = [
      { ref: 'R1', title: 'Alpha', subtitle: '' },
      { ref: 'R2', title: 'Beta', subtitle: '' },
      { ref: 'R3', title: 'Alpha Beta', subtitle: '' },
    ];

    it('should filter items by search query', () => {
      component.browseItems.set(items);
      component.browseSearch.set('alpha');
      const result = component.filteredBrowseItems();
      expect(result.length).toBe(2);
      expect(result[0].ref).toBe('R1');
      expect(result[1].ref).toBe('R3');
    });

    it('should return all items when query empty', () => {
      component.browseItems.set(items);
      component.browseSearch.set('');
      const result = component.filteredBrowseItems();
      expect(result.length).toBe(3);
    });
  });
});
