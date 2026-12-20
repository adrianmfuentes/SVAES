import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { ModalComponent } from './modal.component';
import { TranslationService } from '../../../core/i18n/translation.service';

describe('ModalComponent', () => {
  function render(inputs: Record<string, unknown> = {}) {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        {
          provide: TranslationService,
          useValue: { translateInstant: (k: string) => k, currentLang: 'es', lang$: of('es') },
        },
      ],
    });
    const fixture = TestBed.createComponent(ModalComponent);
    fixture.componentRef.setInput('heading', 'Title');
    for (const [name, value] of Object.entries(inputs)) fixture.componentRef.setInput(name, value);
    const closed = vi.fn<() => void>();
    fixture.componentInstance.closed.subscribe(closed);
    fixture.detectChanges();
    const query = (selector: string) =>
      fixture.nativeElement.querySelector(selector) as HTMLElement | null;
    return { query, closed };
  }

  it('should close from the button and the backdrop, not from the panel', () => {
    const { query, closed } = render();
    query('.modal-panel')!.click();
    expect(closed).not.toHaveBeenCalled();
    query('.modal-close')!.click();
    query('.modal-overlay')!.click();
    expect(closed).toHaveBeenCalledTimes(2);
  });

  it('should render a confirmation without close button', () => {
    const { query } = render({ confirm: true });
    expect(query('.modal-title')!.textContent).toContain('Title');
    expect(query('.modal-close')).toBeNull();
  });

  it('should use a native dialog when asked', () => {
    const { query } = render({ native: true, size: 'sm' });
    expect(query('dialog.modal-overlay .modal-panel-sm')).not.toBeNull();
  });
});
