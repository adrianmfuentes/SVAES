import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { DataExportCardComponent } from './data-export-card.component';
import { AuthService } from '../../../../core/services/auth.service';
import { TranslationService } from '../../../../core/i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
  currentLang: 'es',
  lang$: of('es'),
};

const authMock = {
  getUser: vi.fn().mockReturnValue({ id: 'u1', organization_id: 'org-1' }),
  logout: vi.fn(),
  setup2fa: vi.fn(),
  enable2fa: vi.fn(),
  disable2fa: vi.fn(),
};

describe('DataExportCardComponent', () => {
  let component: DataExportCardComponent;
  let fixture: ComponentFixture<DataExportCardComponent>;
  let httpCtrl: HttpTestingController;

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
    fixture = TestBed.createComponent(DataExportCardComponent);
    component = fixture.componentInstance;
    httpCtrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpCtrl.verify();
    TestBed.resetTestingModule();
  });

  describe('downloadData', () => {
    let createObjectURLSpy: ReturnType<typeof vi.fn>;
    let revokeObjectURLSpy: ReturnType<typeof vi.fn>;
    let anchorClickSpy: ReturnType<typeof vi.fn>;
    let origCreateElement: typeof document.createElement;
    let origAppendChild: typeof document.body.appendChild;
    let origRemoveChild: typeof document.body.removeChild;

    beforeEach(() => {
      fixture.detectChanges();

      createObjectURLSpy = vi.fn().mockReturnValue('blob:test-url');
      revokeObjectURLSpy = vi.fn();
      anchorClickSpy = vi.fn();

      (globalThis.URL as any).createObjectURL = createObjectURLSpy;
      (globalThis.URL as any).revokeObjectURL = revokeObjectURLSpy;

      origCreateElement = document.createElement;
      origAppendChild = document.body.appendChild;
      origRemoveChild = document.body.removeChild;

      (document as any).createElement = vi.fn((tag: string, ...args: unknown[]) => {
        if (tag === 'a') {
          return { href: '', download: '', click: anchorClickSpy, remove: vi.fn() };
        }
        return (origCreateElement as any)(tag, ...args);
      });

      (document.body as any).appendChild = vi.fn((node: Node) => node);
      (document.body as any).removeChild = vi.fn((child: Node) => child);
    });

    afterEach(() => {
      (document as any).createElement = origCreateElement;
      (document.body as any).appendChild = origAppendChild;
      (document.body as any).removeChild = origRemoveChild;
    });

    it('should fetch export data and trigger download on success', () => {
      const data = {
        schema_version: '1.0',
        export_format: 'GDPR Art.20 Data Portability',
        user: {},
      };

      component.downloadData();
      httpCtrl.expectOne('/api/v1/users/me/export').flush(data);

      expect(createObjectURLSpy).toHaveBeenCalledTimes(1);
      expect(anchorClickSpy).toHaveBeenCalledTimes(1);
      expect(revokeObjectURLSpy).toHaveBeenCalledWith('blob:test-url');
      expect(component.exportDataDownloading()).toBe(false);
      expect(component.exportDataError()).toBeNull();
    });

    it('should set error on failure', () => {
      component.downloadData();
      httpCtrl
        .expectOne('/api/v1/users/me/export')
        .flush({ detail: 'Server error' }, { status: 500, statusText: 'Internal Server Error' });

      expect(component.exportDataError()).toBe('profile_page.export_data_error');
      expect(component.exportDataDownloading()).toBe(false);
      expect(createObjectURLSpy).not.toHaveBeenCalled();
    });
  });

  describe('template rendering', () => {
    it('should disable the button while downloading', () => {
      component.exportDataDownloading.set(true);
      fixture.detectChanges();
      const btn = fixture.nativeElement.querySelector('.export-data-card .btn-danger');
      expect(btn.textContent).toContain('profile_page.export_data_downloading');
      expect((btn as HTMLButtonElement).disabled).toBe(true);
    });

    it('should show the error message', () => {
      component.exportDataError.set('test error');
      fixture.detectChanges();
      expect(
        fixture.nativeElement.querySelector('.export-data-card .alert-error').textContent,
      ).toContain('test error');
    });
  });
});
