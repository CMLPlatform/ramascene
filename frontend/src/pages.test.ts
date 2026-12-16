import { describe, expect, it } from 'vitest';
import { pageFromHash } from './pages';

describe('pageFromHash', () => {
  it('opens the landing page when there is no hash', () => {
    expect(pageFromHash('')).toBe('home');
    expect(pageFromHash('#home')).toBe('home');
  });

  it('opens the analysis and about pages from their hashes', () => {
    expect(pageFromHash('#analysis')).toBe('analysis');
    expect(pageFromHash('#about')).toBe('about');
  });

  it('opens the landing page for an unknown hash', () => {
    expect(pageFromHash('#nothing')).toBe('home');
  });
});
