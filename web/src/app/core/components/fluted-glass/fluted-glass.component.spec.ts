import { TestBed } from '@angular/core/testing';
import { afterEach, expect, it, vi } from 'vitest';
import { FlutedGlassComponent, GlassScene } from './fluted-glass.component';

afterEach(() => vi.restoreAllMocks());

it('paints every kind of scene, follows pointer, scroll and resize, and cleans up', async () => {
  // jsdom no implementa canvas: cualquier llamada al contexto responde con este doble.
  const fn = (): unknown => ({ width: 100, addColorStop: () => undefined });
  const ctx = new Proxy({} as Record<string | symbol, unknown>, {
    get: (target, key) => target[key] ?? fn,
    set: (target, key, value) => ((target[key] = value), true),
  });
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(ctx as never);
  vi.stubGlobal('matchMedia', () => ({ matches: false }));
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = fn;
      disconnect = fn;
    },
  );
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => setTimeout(cb, 0));

  const section = document.body.appendChild(document.createElement('section'));
  section.id = 'scene';
  vi.spyOn(section, 'getBoundingClientRect').mockReturnValue({
    top: 0,
    bottom: 600,
    left: 0,
    right: 1000,
    width: 1000,
    height: 600,
  } as DOMRect);
  const scene: GlassScene = {
    selector: '#scene',
    ground: '#fff',
    art: '42',
    scrollClear: true,
    rest: 0.2,
    blobs: [{ x: 0.5, y: 0.5, r: 0.2, color: '#000000' }],
    words: (['check', 'warn', 'cross', 'dash'] as const).map((mark) => ({
      text: mark,
      color: '#000',
      mark,
    })),
  };

  const fixture = TestBed.createComponent(FlutedGlassComponent);
  fixture.componentRef.setInput('scenes', [scene]);
  const ready = vi.fn();
  fixture.componentInstance.ready.subscribe(ready);
  fixture.detectChanges();
  await vi.waitFor(() => expect(ready).toHaveBeenCalled());

  document.dispatchEvent(new MouseEvent('pointermove', { clientX: 100, clientY: 100 }));
  window.dispatchEvent(new Event('scroll'));
  window.dispatchEvent(new Event('resize'));
  await new Promise((resolve) => setTimeout(resolve, 50));
  document.documentElement.dispatchEvent(new Event('pointerleave'));

  expect(() => fixture.destroy()).not.toThrow();
  section.remove();
  vi.unstubAllGlobals();
});
