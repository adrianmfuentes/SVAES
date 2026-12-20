import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { DataTableComponent } from './data-table.component';

@Component({
  imports: [DataTableComponent],
  template: `
    <app-data-table [fixed]="true">
      <thead>
        <tr>
          <th scope="col">Name</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Acme</td>
        </tr>
      </tbody>
    </app-data-table>
  `,
})
class HostComponent {}

describe('DataTableComponent', () => {
  it('should wrap the projected head and body in one table', () => {
    const fixture = TestBed.createComponent(HostComponent);
    fixture.detectChanges();
    const table = fixture.nativeElement.querySelector('table.data-table') as HTMLTableElement;
    expect(table.classList).toContain('data-table-fixed');
    expect(table.querySelector('thead th')!.textContent).toBe('Name');
    expect(table.querySelector('tbody td')!.textContent).toBe('Acme');
  });
});
