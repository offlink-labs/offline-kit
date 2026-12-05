import {useState} from 'react';

export type ItemLayout = 'cards' | 'table';
type LayoutTab = 'home' | 'search' | 'library';

export function useItemLayout(tab: LayoutTab) {
  const key = `offlink.layout.${tab}`;
  const [layout, setLayout] = useState<ItemLayout>(() => {
    try {
      return window.localStorage.getItem(key) === 'table' ? 'table' : 'cards';
    } catch {
      return 'cards';
    }
  });

  function chooseLayout(next: ItemLayout) {
    setLayout(next);
    try {
      window.localStorage.setItem(key, next);
    } catch {
      // The toggle still works when the browser blocks persistent storage.
    }
  }

  return [layout, chooseLayout] as const;
}
