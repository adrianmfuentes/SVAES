import { Directive, ElementRef, HostListener, inject } from '@angular/core';

/** On submit, moves focus to the first field that fails validation, so the button never seems to do nothing. */
@Directive({ selector: 'form[formGroup]', standalone: true })
export class FocusInvalidDirective {
  private readonly form = inject<ElementRef<HTMLFormElement>>(ElementRef);

  @HostListener('submit')
  focusFirstInvalid(): void {
    this.form.nativeElement
      .querySelector<HTMLElement>('input.ng-invalid, select.ng-invalid, textarea.ng-invalid')
      ?.focus();
  }
}
