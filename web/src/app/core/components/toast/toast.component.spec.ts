import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ToastComponent } from './toast.component';
import { ToastService, Toast } from '../../services/toast.service';
import { TranslationService } from '../../i18n/translation.service';

const tsMock = {
  translateInstant: vi.fn((key: string) => key),
};

describe('ToastComponent', () => {
  let component: ToastComponent;
  let fixture: ComponentFixture<ToastComponent>;
  let toastService: ToastService;

  const mockToasts: Toast[] = [
    { id: 1, message: 'Success message', type: 'success', duration: 4000 },
    { id: 2, message: 'Error message', type: 'error', duration: 5000 },
    { id: 3, message: 'Warning message', type: 'warning', duration: 4500 },
    { id: 4, message: 'Info message', type: 'info', duration: 4000 },
  ];

  beforeEach(() => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: TranslationService, useValue: tsMock },
      ],
    });

    toastService = TestBed.inject(ToastService);
    fixture = TestBed.createComponent(ToastComponent);
    component = fixture.componentInstance;
  });

  afterEach(() => {
    TestBed.resetTestingModule();
  });

  it('should call dismiss when close button is clicked', () => {
    toastService.show('Click me', 'info');
    fixture.detectChanges();

    const closeBtn = fixture.nativeElement.querySelector('.toast-close');
    closeBtn.click();
    fixture.detectChanges();

    expect(toastService.toasts().length).toBe(0);
  });

  it('should render all four toast types correctly', () => {
    mockToasts.forEach(toast => toastService.show(toast.message, toast.type));
    fixture.detectChanges();

    const toastElements = fixture.nativeElement.querySelectorAll('.toast');
    expect(toastElements.length).toBe(4);

    expect(fixture.nativeElement.querySelector('.toast-success')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('.toast-error')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('.toast-warning')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('.toast-info')).toBeTruthy();
  });
});
