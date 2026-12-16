// The app has three pages, chosen by the URL hash. An empty or unknown hash opens the landing page.
export type Page = 'home' | 'analysis' | 'about';

export function pageFromHash(hash: string): Page {
  if (hash === '#analysis') return 'analysis';
  if (hash === '#about') return 'about';
  return 'home';
}
