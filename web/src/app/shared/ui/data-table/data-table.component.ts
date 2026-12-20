import { Component, ViewEncapsulation, input } from '@angular/core';

/**
 * Data table: hairline rows that stack on narrow screens (each `td` needs `data-label`).
 * Project `<thead>` and `<tbody>`; style cells from the page with `app-data-table td { … }`.
 */
@Component({
  selector: 'app-data-table',
  template: '<table class="data-table" [class.data-table-fixed]="fixed()"><ng-content /></table>',
  styleUrls: ['./data-table.component.scss'],
  // the cells belong to the page that projects them
  encapsulation: ViewEncapsulation.None,
})
export class DataTableComponent {
  /** Column widths come from the headings (`table-layout: fixed`), not from the content. */
  readonly fixed = input(false);
}
